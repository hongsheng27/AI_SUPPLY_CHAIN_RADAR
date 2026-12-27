"""Opening a mapping run: POST /theses/{id}/map-evidence without a run_id
(week-10.md §1.4 steps 0 to 3, §2.5).

Everything runs on an in-memory database with stand-in providers. Traces go to
a temporary folder, never to the repo's outputs/.
"""

import json
import re
from collections.abc import Generator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from fastapi import HTTPException, status
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.prompts.map_thesis_impact import THESIS_IMPACT_PROMPT_TEMPLATE
from backend.app.ai.providers.mock_provider import MockProvider
from backend.app.api.dependencies import (
    get_db,
    get_embedding_provider,
    get_llm_provider,
)
from backend.app.core.database import ROOT_DIR, Base
from backend.app.main import app
from backend.app.models import (
    InvestmentThesis,
    PipelineRun,
    PromptVersion,
    SignalEmbedding,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.theses import evidence_mapping_service
from backend.app.services.theses.candidate_generation import (
    RetrievalV1Strategy,
    SignalEmbeddingCache,
)
from backend.app.services.theses.evidence_mapping_service import (
    RUN_TYPE,
    MappingRefusedError,
    open_mapping_run,
    repo_path,
)
from backend.tests.test_candidate_generation import (
    TABLES as CANDIDATE_TABLES,
)
from backend.tests.test_candidate_generation import (
    add_company,
    add_document,
    add_node,
    add_run,
    add_signal,
    relate,
)
from backend.tests.test_retrieval_v1 import KeywordEmbeddings

TABLES = [
    *CANDIDATE_TABLES,
    InvestmentThesis.__table__,
    ThesisAssumption.__table__,
    ThesisImpact.__table__,
    PipelineRun.__table__,
    PromptVersion.__table__,
    SignalEmbedding.__table__,
]
CONFIRM_PROVIDER_ACTION = {"X-Confirm-Provider-Action": "true"}


class CountingJudge(MockProvider):
    """The mock, named like the production model and counting its calls."""

    model = "claude-sonnet-5"

    def __init__(self) -> None:
        self.calls = 0

    def generate_tool_input(self, **kwargs: Any) -> dict[str, Any]:
        self.calls += 1
        return super().generate_tool_input(**kwargs)


class BrokenEmbeddings(KeywordEmbeddings):
    def embed_texts(self, texts: list[str], **kwargs: Any) -> list[list[float]]:
        raise RuntimeError("the embedding service refused")


@dataclass(frozen=True)
class Seeded:
    thesis_id: int
    hbm_assumption: int
    power_assumption: int
    signals: dict[str, int]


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


def seed(db: Session, status: str = "confirmed") -> Seeded:
    """Two assumptions over four current signals; one pair already judged."""

    hbm = add_node(db, "HBM")
    dram = add_node(db, "DRAM")
    relate(db, hbm, dram)
    micron = add_company(db, "Micron")

    document = add_document(db)
    run = add_run(db, document_id=document)
    signals = {
        "hbm": add_signal(db, run_id=run, node_id=hbm, summary="HBM orders"),
        "dram": add_signal(db, run_id=run, node_id=dram, summary="DRAM prices"),
        "micron": add_signal(db, run_id=run, company_id=micron.id, summary="power"),
        "pcb": add_signal(db, run_id=run, summary="PCB lead times"),
    }

    thesis = InvestmentThesis(title="AI capex", status=status)
    db.add(thesis)
    db.flush()
    hbm_assumption = ThesisAssumption(
        thesis_id=thesis.id,
        description="Micron cannot ship enough HBM.",
        related_node_id=hbm,
    )
    power_assumption = ThesisAssumption(
        thesis_id=thesis.id,
        description="Power limits data centres.",
    )
    db.add_all([hbm_assumption, power_assumption])
    db.flush()
    db.add(
        ThesisImpact(
            thesis_id=thesis.id,
            assumption_id=hbm_assumption.id,
            signal_id=signals["hbm"],
            impact="support",
            impact_weight="high",
        )
    )
    db.commit()

    return Seeded(
        thesis_id=thesis.id,
        hbm_assumption=hbm_assumption.id,
        power_assumption=power_assumption.id,
        signals=signals,
    )


def strategy_for(
    db: Session,
    provider: KeywordEmbeddings | None = None,
    semantic_top_k: int = 1,
) -> RetrievalV1Strategy:
    return RetrievalV1Strategy(
        resolver=CompanyResolver(db),
        embeddings=SignalEmbeddingCache(provider or KeywordEmbeddings()),
        semantic_top_k=semantic_top_k,
    )


def open_run(db: Session, seeded: Seeded, **kwargs: Any) -> Any:
    return open_mapping_run(
        db=db,
        thesis=db.get(InvestmentThesis, seeded.thesis_id),
        strategy=kwargs.pop("strategy", None) or strategy_for(db),
        provider=kwargs.pop("provider", None) or CountingJudge(),
        **kwargs,
    )


def runs(db: Session) -> list[PipelineRun]:
    return list(db.scalars(select(PipelineRun).order_by(PipelineRun.id)))


# --- the service ----------------------------------------------------------------


def test_opening_writes_the_plan_to_the_ledger(db: Session, trace_dir: Path) -> None:
    seeded = seed(db)
    judge = CountingJudge()

    opened = open_run(db, seeded, provider=judge)
    db.commit()

    [run] = runs(db)
    ledger = run.run_metadata
    hbm, power = str(seeded.hbm_assumption), str(seeded.power_assumption)
    signal = seeded.signals

    assert opened.run.id == run.id
    assert run.run_type == RUN_TYPE
    assert run.status == "running"
    assert run.started_at is not None
    assert run.ended_at is None
    assert ledger["thesis_id"] == seeded.thesis_id
    assert ledger["before_states"] == {
        hbm: "supported_by_current_evidence",
        power: "missing_evidence",
    }
    assert ledger["strategies"] == {"retrieval_v1": {"semantic_top_k": 1, "cap": 80}}
    assert ledger["model"] == "claude-sonnet-5"
    assert ledger["prompt_version_ids"] == {"thesis_impact": None}
    assert ledger["signal_pool"]["count"] == 4
    assert ledger["embeddings"] == {"model": "KeywordEmbeddings", "texts_embedded": 4}
    assert ledger["assumptions"][hbm]["retrieval_v1"] == {
        "channel_counts": {"node": 1, "node_1hop": 1, "company": 1, "semantic": 1},
        "candidate_ids": [signal["hbm"], signal["micron"], signal["dram"]],
        "dropped": [],
        "judged": 0,
        "skipped_existing": 1,
        "failed": 0,
    }
    assert ledger["assumptions"][power]["retrieval_v1"]["candidate_ids"] == [
        signal["micron"]
    ]
    assert ledger["totals"] == {
        "planned": 3,
        "judged": 0,
        "skipped_existing": 1,
        "failed": 0,
    }
    assert opened.total_pairs == 3
    trace_file = Path(ledger["trace_file"])
    assert trace_file.parent == trace_dir / "memory"
    assert re.fullmatch(rf"run-{run.id}-[0-9a-f]{{8}}\.jsonl", trace_file.name)
    assert judge.calls == 0


def test_the_trace_gets_one_candidates_line_per_assumption(
    db: Session, trace_dir: Path
) -> None:
    seeded = seed(db)
    run_id = open_run(db, seeded).run.id

    [path] = (trace_dir / "memory").glob(f"run-{run_id}-*.jsonl")
    lines = [json.loads(line) for line in path.read_text().splitlines()]

    assert [(line["event"], line["assumption_id"]) for line in lines] == [
        ("candidates", seeded.hbm_assumption),
        ("candidates", seeded.power_assumption),
    ]
    assert all(line["trace_id"] == run_id for line in lines)
    assert lines[1]["channel_counts"] == {
        "node": 0,
        "node_1hop": 0,
        "company": 0,
        "semantic": 1,
    }
    assert lines[0]["dropped_count"] == 0


def test_the_recorded_judge_prompt_is_named_in_the_ledger(db: Session) -> None:
    seeded = seed(db)
    # The newest row is not the template in code, so only matching on the text
    # finds the right one.
    for text in (THESIS_IMPACT_PROMPT_TEMPLATE, "a later edit, never run"):
        db.add(
            PromptVersion(
                name="map_thesis_impact",
                version="v",
                task_type="thesis_impact",
                prompt_text=text,
            )
        )
    db.flush()
    current = db.scalar(
        select(PromptVersion.id).where(
            PromptVersion.prompt_text == THESIS_IMPACT_PROMPT_TEMPLATE
        )
    )

    run = open_run(db, seeded).run

    assert run.run_metadata["prompt_version_ids"] == {"thesis_impact": current}


@pytest.mark.parametrize("status", ["draft", "archived"])
def test_only_a_confirmed_thesis_opens_a_run(
    db: Session, trace_dir: Path, status: str
) -> None:
    seeded = seed(db, status=status)

    with pytest.raises(MappingRefusedError, match=f"this one is {status}"):
        open_run(db, seeded)

    assert runs(db) == []
    assert not trace_dir.exists()


def test_an_open_run_is_resumed_not_doubled(db: Session) -> None:
    seeded = seed(db)
    first = open_run(db, seeded).run
    db.commit()

    with pytest.raises(MappingRefusedError, match=f"run_id {first.id}"):
        open_run(db, seeded)

    first.status = "success"
    db.commit()

    second = open_run(db, seeded).run
    assert second.id != first.id


def test_a_run_on_another_thesis_does_not_block_this_one(db: Session) -> None:
    seeded = seed(db)
    db.add(
        PipelineRun(
            run_type=RUN_TYPE,
            status="running",
            run_metadata={"thesis_id": seeded.thesis_id + 1},
        )
    )
    db.commit()

    assert open_run(db, seeded).run.run_metadata["thesis_id"] == seeded.thesis_id


def test_a_failure_while_planning_leaves_no_run(db: Session, trace_dir: Path) -> None:
    seeded = seed(db)

    with pytest.raises(RuntimeError, match="refused"):
        open_run(db, seeded, strategy=strategy_for(db, BrokenEmbeddings()))

    assert runs(db) == []
    assert not trace_dir.exists()


def test_a_trace_inside_the_repo_is_recorded_relative_to_it() -> None:
    inside = ROOT_DIR / "outputs" / "traces" / "run-7.jsonl"

    assert repo_path(inside) == "outputs/traces/run-7.jsonl"
    assert repo_path(Path("/elsewhere/run-7.jsonl")) == "/elsewhere/run-7.jsonl"


# --- the route ------------------------------------------------------------------


@pytest.fixture
def judge() -> CountingJudge:
    return CountingJudge()


@pytest.fixture
def client(engine: Engine, judge: CountingJudge) -> Generator[TestClient, None, None]:
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db() -> Generator[Session, None, None]:
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_provider] = lambda: judge
    app.dependency_overrides[get_embedding_provider] = KeywordEmbeddings

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def map_evidence(
    client: TestClient,
    thesis_id: int,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = CONFIRM_PROVIDER_ACTION,
) -> Any:
    return client.post(
        f"/theses/{thesis_id}/map-evidence",
        json=body,
        headers=headers,
    )


def test_the_route_opens_a_run_and_commits_it(
    client: TestClient, db: Session, judge: CountingJudge
) -> None:
    seeded = seed(db)

    response = map_evidence(client, seeded.thesis_id)

    assert response.status_code == 200, response.text
    body = response.json()
    [run] = runs(db)
    # Thirty semantic hits per assumption reach all four signals: eight pairs,
    # one of them judged before.
    assert body == {
        "run_id": run.id,
        "phase": "judging",
        "done": 0,
        "total": 7,
        "failed": 0,
        "changed_assumptions": None,
        "agent": None,
    }
    assert run.run_metadata["strategies"] == {
        "retrieval_v2": {"semantic_top_k": 30, "cap": 80}
    }
    assert judge.calls == 0


def test_the_route_needs_the_provider_action_header(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)

    response = map_evidence(client, seeded.thesis_id, headers={})

    assert response.status_code == 428
    assert runs(db) == []


@pytest.mark.parametrize(
    ("thesis_status", "expected"),
    [("draft", 409), ("archived", 409)],
)
def test_the_route_refuses_a_thesis_that_is_not_confirmed(
    client: TestClient, db: Session, thesis_status: str, expected: int
) -> None:
    seeded = seed(db, status=thesis_status)

    assert map_evidence(client, seeded.thesis_id).status_code == expected
    assert runs(db) == []


def test_the_route_reports_a_missing_thesis(client: TestClient) -> None:
    assert map_evidence(client, 999).status_code == 404


def test_a_second_open_names_the_run_to_continue(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]

    response = map_evidence(client, seeded.thesis_id)

    assert response.status_code == 409
    assert f"run_id {run_id}" in response.json()["detail"]


def test_continuing_a_missing_run_is_not_found(client: TestClient, db: Session) -> None:
    seeded = seed(db)

    response = map_evidence(client, seeded.thesis_id, {"run_id": 1})

    assert response.status_code == 404
    assert runs(db) == []


@pytest.mark.parametrize(
    "body",
    [{"max_pairs": 0}, {"max_pairs": 51}, {"run_id": 0}, {"thesis_id": 1}],
    ids=["max_pairs 0", "max_pairs 51", "run_id 0", "unknown field"],
)
def test_a_bad_request_body_is_refused(
    client: TestClient, db: Session, body: dict[str, Any]
) -> None:
    seeded = seed(db)

    assert map_evidence(client, seeded.thesis_id, body).status_code == 422
    assert runs(db) == []


def test_a_refused_run_mode_stops_before_anything_is_planned(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)

    def refuse() -> None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Dev mode writes only to ai_radar_dev.",
        )

    app.dependency_overrides[get_llm_provider] = refuse

    response = map_evidence(client, seeded.thesis_id)

    assert response.status_code == 409
    assert runs(db) == []
