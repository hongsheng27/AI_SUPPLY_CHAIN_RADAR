"""Reading mapping runs back: GET /theses/{id}/runs and the gap explanation on
the thesis detail (week-10.md §2.6, §2.7 item 3).

Same seed as the mapping tests. Through the route, thirty semantic hits reach
all four signals, so each assumption has four candidates and the run owes
seven pairs. Before any run the power assumption has no evidence. Everything
runs on an in-memory database with stand-in providers; traces go to a
temporary folder.
"""

from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.dependencies import (
    get_db,
    get_embedding_provider,
    get_llm_provider,
)
from backend.app.core.database import Base
from backend.app.main import app
from backend.app.models import InvestmentThesis, PipelineRun
from backend.app.services.theses import evidence_mapping_service
from backend.app.services.theses.mapping_run_read_service import evidence_gaps
from backend.tests.test_evidence_mapping_judging import (
    FailingJudge,
    map_evidence,
    register_judge_prompt,
)
from backend.tests.test_evidence_mapping_open import (
    TABLES,
    CountingJudge,
    Seeded,
    seed,
)
from backend.tests.test_retrieval_v1 import KeywordEmbeddings


class NeutralJudge(CountingJudge):
    """Judges every pair as pointing no way."""

    def generate_tool_input(self, **kwargs: Any) -> dict[str, Any]:
        return {**super().generate_tool_input(**kwargs), "impact": "neutral"}


@pytest.fixture
def engine() -> Generator[Engine, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine, tables=TABLES)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def trace_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory = tmp_path / "traces"
    monkeypatch.setattr(evidence_mapping_service, "TRACE_DIR", directory)
    return directory


@pytest.fixture
def client(engine: Engine) -> Generator[TestClient, None, None]:
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db() -> Generator[Session, None, None]:
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_provider] = CountingJudge
    app.dependency_overrides[get_embedding_provider] = KeywordEmbeddings

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def use_judge(judge: CountingJudge) -> None:
    app.dependency_overrides[get_llm_provider] = lambda: judge


def run_to_the_end(client: TestClient, seeded: Seeded) -> int:
    """Open a run and judge all it owes in one step; returns its id."""

    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    body = map_evidence(client, seeded.thesis_id, {"run_id": run_id, "max_pairs": 50})
    assert body.json()["phase"] == "done", body.text
    return run_id


def assumptions_of(client: TestClient, seeded: Seeded) -> dict[int, dict[str, Any]]:
    response = client.get(f"/theses/{seeded.thesis_id}")
    assert response.status_code == 200, response.text
    return {item["id"]: item for item in response.json()["assumptions"]}


def runs_of(client: TestClient, thesis_id: int) -> Any:
    return client.get(f"/theses/{thesis_id}/runs")


# --- GET /theses/{id}/runs --------------------------------------------------------


def test_a_thesis_never_mapped_has_no_runs(client: TestClient, db: Session) -> None:
    seeded = seed(db)

    response = runs_of(client, seeded.thesis_id)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_a_closed_run_is_listed_with_its_plan_and_counts(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)
    prompt_id = register_judge_prompt(db)
    run_id = run_to_the_end(client, seeded)

    [item] = runs_of(client, seeded.thesis_id).json()["items"]

    assert item["started_at"] is not None
    assert item["ended_at"] is not None
    assert {
        key: value
        for key, value in item.items()
        if key not in {"started_at", "ended_at"}
    } == {
        "id": run_id,
        "status": "success",
        "error_message": None,
        "model": "claude-sonnet-5",
        "strategies": {"retrieval_v2": {"semantic_top_k": 30, "cap": 80}},
        "prompt_version_ids": {"thesis_impact": prompt_id},
        "totals": {"planned": 7, "judged": 7, "skipped_existing": 1, "failed": 0},
        # The power assumption goes from missing to supported.
        "changed_count": 1,
    }


def test_runs_are_listed_newest_first_and_only_for_this_thesis(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    first = run_to_the_end(client, seeded)
    open_run = map_evidence(client, seeded.thesis_id).json()["run_id"]
    other = InvestmentThesis(title="Other", status="confirmed")
    db.add(other)
    db.flush()
    db.add_all(
        [
            # Another thesis's run, and a run of another kind naming this thesis.
            PipelineRun(
                run_type="thesis_evidence_mapping",
                status="success",
                run_metadata={"thesis_id": other.id},
            ),
            PipelineRun(
                run_type="something_else",
                status="success",
                run_metadata={"thesis_id": seeded.thesis_id},
            ),
        ]
    )
    db.commit()

    body = runs_of(client, seeded.thesis_id).json()

    assert body["total"] == 2
    assert [item["id"] for item in body["items"]] == [open_run, first]
    assert [item["status"] for item in body["items"]] == ["running", "success"]
    # An open run has changed nothing yet.
    assert body["items"][0]["changed_count"] is None


def test_a_run_closed_as_failed_says_why(client: TestClient, db: Session) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    switched = CountingJudge()
    switched.model = "another-model"
    use_judge(switched)
    assert map_evidence(client, seeded.thesis_id, {"run_id": run_id}).status_code == 409

    [item] = runs_of(client, seeded.thesis_id).json()["items"]

    assert item["status"] == "failed"
    assert "another-model" in item["error_message"]
    assert item["changed_count"] is None


def test_the_runs_of_a_missing_thesis_are_not_found(client: TestClient) -> None:
    assert runs_of(client, 999).status_code == 404


# --- the gap explanation on the thesis detail -------------------------------------


def test_no_run_means_no_gap_explanation(client: TestClient, db: Session) -> None:
    seeded = seed(db)

    power = assumptions_of(client, seeded)[seeded.power_assumption]

    assert power["evidence_state"] == "missing_evidence"
    assert power["evidence_gap"] is None


def test_a_missing_assumption_explains_how_it_was_looked_for(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    # Every pair fails, so the power assumption stays missing.
    use_judge(FailingJudge(fails_on=""))
    run_id = run_to_the_end(client, seeded)

    assumptions = assumptions_of(client, seeded)
    power = assumptions[seeded.power_assumption]
    gap = power["evidence_gap"]

    assert power["evidence_state"] == "missing_evidence"
    assert gap["run_id"] == run_id
    assert gap["ended_at"] is not None
    assert gap["scans"] == [
        {
            "strategy": "retrieval_v2",
            "channel_counts": {
                "node": 0,
                "node_1hop": 0,
                "company": 0,
                "semantic": 4,
            },
            "candidates": 4,
            "dropped": 0,
            "judged": 0,
            "skipped_existing": 0,
            "failed": 4,
        }
    ]
    # Supported: it has evidence that points a way, so no gap to explain.
    assert assumptions[seeded.hbm_assumption]["evidence_gap"] is None


def test_an_inconclusive_assumption_explains_its_gap_too(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    use_judge(NeutralJudge())
    run_id = run_to_the_end(client, seeded)

    power = assumptions_of(client, seeded)[seeded.power_assumption]

    assert power["evidence_state"] == "inconclusive_evidence"
    assert power["evidence_gap"]["run_id"] == run_id
    [scan] = power["evidence_gap"]["scans"]
    assert (scan["candidates"], scan["judged"], scan["failed"]) == (4, 4, 0)


def test_the_gap_comes_from_the_latest_run_that_closed_as_a_success(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    use_judge(FailingJudge(fails_on=""))
    closed = run_to_the_end(client, seeded)
    # A newer run cut short, and a newer one still open: neither finished
    # looking, so neither explains the gap.
    cut_short = map_evidence(client, seeded.thesis_id).json()["run_id"]
    switched = FailingJudge(fails_on="")
    switched.model = "another-model"
    use_judge(switched)
    assert (
        map_evidence(client, seeded.thesis_id, {"run_id": cut_short}).status_code == 409
    )
    use_judge(FailingJudge(fails_on=""))
    map_evidence(client, seeded.thesis_id)

    power = assumptions_of(client, seeded)[seeded.power_assumption]

    assert power["evidence_gap"]["run_id"] == closed


def test_an_assumption_the_run_did_not_cover_has_no_gap(db: Session) -> None:
    seeded = seed(db)
    db.add(
        PipelineRun(
            run_type="thesis_evidence_mapping",
            status="success",
            run_metadata={
                "thesis_id": seeded.thesis_id,
                "assumptions": {
                    str(seeded.hbm_assumption): {
                        "retrieval_v1": {
                            # Two channels found the same signal; the cap
                            # cut another.
                            "channel_counts": {"node": 1, "semantic": 2},
                            "candidate_ids": [1],
                            "dropped": [2],
                            "judged": 1,
                            "skipped_existing": 0,
                            "failed": 0,
                        }
                    }
                },
            },
        )
    )
    db.commit()

    gaps = evidence_gaps(
        db,
        seeded.thesis_id,
        [seeded.hbm_assumption, seeded.power_assumption],
    )

    assert set(gaps) == {seeded.hbm_assumption}
    [scan] = gaps[seeded.hbm_assumption].scans
    assert (scan.candidates, scan.dropped) == (1, 1)
    assert evidence_gaps(db, seeded.thesis_id, []) == {}
