"""Closing a mapping run: the step that leaves no pair owed records the after
states and closes the run, and the answer names what changed (week-10.md §1.4
steps 8 to 10, §2.5, §2.6).

Same seed as the opening and judging tests. Before the run the HBM assumption
is supported (one pair judged before) and the power assumption has no
evidence. Everything runs on an in-memory database with stand-in providers;
traces go to a temporary folder.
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
from backend.app.models import (
    InvestmentThesis,
    PipelineRun,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.services.theses import evidence_mapping_service
from backend.app.services.theses.evidence_mapping_service import changed_assumptions
from backend.app.services.theses.run_ledger import write_ledger
from backend.tests.ledger_builders import make_ledger
from backend.tests.test_evidence_mapping_judging import (
    FailingJudge,
    map_evidence,
    opened_run,
    owed,
    register_judge_prompt,
    step,
)
from backend.tests.test_evidence_mapping_open import (
    TABLES,
    CountingJudge,
    runs,
    seed,
)
from backend.tests.test_retrieval_v1 import KeywordEmbeddings

SUPPORTED = "supported_by_current_evidence"
MISSING = "missing_evidence"
MIXED = "mixed_evidence"


class WeakeningJudge(CountingJudge):
    """Judges a pair as weakening when its prompt holds the given text."""

    def __init__(self, weakens: str) -> None:
        super().__init__()
        self.weakens = weakens

    def generate_tool_input(self, **kwargs: Any) -> dict[str, Any]:
        reply = super().generate_tool_input(**kwargs)
        if self.weakens in kwargs["prompt"]:
            return {**reply, "impact": "weaken"}
        return reply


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


def ledger_of(db: Session, run_id: int) -> dict[str, Any]:
    db.expire_all()
    return db.get(PipelineRun, run_id).run_metadata


# --- the service ----------------------------------------------------------------


def test_the_step_that_leaves_nothing_owed_closes_the_run(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = CountingJudge()
    hbm, power = str(seeded.hbm_assumption), str(seeded.power_assumption)

    first = step(db, seeded, run_id, judge, max_pairs=2)
    assert not first.closed
    assert first.run.status == "running"
    assert "after_states" not in ledger_of(db, run_id)

    last = step(db, seeded, run_id, judge, max_pairs=2)

    run = db.get(PipelineRun, run_id)
    assert last.closed
    assert (last.judged, last.remaining) == (1, 0)
    assert run.status == "success"
    assert run.ended_at is not None
    assert run.error_message is None
    assert ledger_of(db, run_id)["after_states"] == {hbm: SUPPORTED, power: SUPPORTED}
    assert ledger_of(db, run_id)["before_states"] == {hbm: SUPPORTED, power: MISSING}


def test_failed_pairs_do_not_stop_the_run_closing_as_a_success(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)

    result = step(db, seeded, run_id, FailingJudge(fails_on="DRAM prices"))

    assert result.closed
    assert (result.judged, result.failed) == (2, 1)
    assert db.get(PipelineRun, run_id).status == "success"
    assert ledger_of(db, run_id)["totals"]["failed"] == 1


def test_a_closed_run_answers_again_without_calling_or_checking(
    db: Session,
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    step(db, seeded, run_id, CountingJudge())
    closed_ledger = ledger_of(db, run_id)
    # Neither would let an open run continue; a closed one has nothing to do.
    db.get(InvestmentThesis, seeded.thesis_id).status = "archived"
    db.commit()
    judge = CountingJudge()
    judge.model = "another-model"

    again = step(db, seeded, run_id, judge)

    assert again.closed
    assert (again.judged, again.failed, again.remaining) == (0, 0, 0)
    assert judge.calls == 0
    assert ledger_of(db, run_id) == closed_ledger
    assert db.get(PipelineRun, run_id).status == "success"


def test_a_run_that_owes_nothing_closes_on_its_first_step(db: Session) -> None:
    seeded = seed(db)
    for assumption_id, signal_id in owed(seeded):
        db.add(
            ThesisImpact(
                thesis_id=seeded.thesis_id,
                assumption_id=assumption_id,
                signal_id=signal_id,
                impact="neutral",
                impact_weight="low",
            )
        )
    db.commit()
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = CountingJudge()

    result = step(db, seeded, run_id, judge)

    assert ledger_of(db, run_id)["totals"]["planned"] == 0
    assert result.closed
    assert judge.calls == 0


def test_a_close_that_fails_is_done_by_the_next_step(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = CountingJudge()
    working = evidence_mapping_service.evidence_states

    def broken(*args: Any, **kwargs: Any) -> dict[str, str]:
        raise RuntimeError("the database went away")

    monkeypatch.setattr(evidence_mapping_service, "evidence_states", broken)
    with pytest.raises(RuntimeError):
        step(db, seeded, run_id, judge)
    db.rollback()

    # The pairs were saved before the close failed, and the run is still open.
    assert db.get(PipelineRun, run_id).status == "running"
    assert ledger_of(db, run_id)["totals"]["judged"] == 3

    monkeypatch.setattr(evidence_mapping_service, "evidence_states", working)
    result = step(db, seeded, run_id, judge)

    assert result.closed
    assert judge.calls == 3


def test_changed_assumptions_names_only_the_changes_in_id_order(
    db: Session,
) -> None:
    seeded = seed(db)
    hbm, power = seeded.hbm_assumption, seeded.power_assumption
    unclosed = ThesisAssumption(thesis_id=seeded.thesis_id, description="Not closed.")
    db.add(unclosed)
    db.flush()
    run = PipelineRun(run_type="thesis_evidence_mapping", status="success")
    write_ledger(
        run,
        make_ledger(
            # Keyed out of order; one assumption the after states do not have.
            before_states={power: MISSING, hbm: SUPPORTED, unclosed.id: MISSING},
            after_states={hbm: MIXED, power: SUPPORTED},
        ),
    )
    db.add(run)
    db.commit()

    changes = changed_assumptions(db, run)

    assert [change.model_dump(mode="json") for change in changes] == [
        {
            "assumption_id": hbm,
            "description": "Micron cannot ship enough HBM.",
            "before": SUPPORTED,
            "after": MIXED,
        },
        {
            "assumption_id": power,
            "description": "Power limits data centres.",
            "before": MISSING,
            "after": SUPPORTED,
        },
    ]

    write_ledger(
        run,
        make_ledger(before_states={hbm: SUPPORTED}, after_states={hbm: SUPPORTED}),
    )
    assert changed_assumptions(db, run) == []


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


def test_the_route_answers_done_with_what_changed(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    judge = WeakeningJudge(weakens="DRAM prices")
    app.dependency_overrides[get_llm_provider] = lambda: judge
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]

    response = map_evidence(
        client, seeded.thesis_id, {"run_id": run_id, "max_pairs": 50}
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "run_id": run_id,
        "phase": "done",
        "done": 7,
        "total": 7,
        "failed": 0,
        "changed_assumptions": [
            {
                "assumption_id": seeded.hbm_assumption,
                "description": "Micron cannot ship enough HBM.",
                "before": SUPPORTED,
                "after": MIXED,
            },
            # Thirty semantic hits bring DRAM prices to this one too.
            {
                "assumption_id": seeded.power_assumption,
                "description": "Power limits data centres.",
                "before": MISSING,
                "after": MIXED,
            },
        ],
        "agent": None,
    }
    assert [run.status for run in runs(db)] == ["success"]

    # The answer was lost, say, and the page sends the step again.
    again = map_evidence(client, seeded.thesis_id, {"run_id": run_id})
    assert again.json() == response.json()
    assert judge.calls == 7


def test_the_route_answers_an_empty_list_when_nothing_changed(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    # Every pair fails, so no state moves.
    app.dependency_overrides[get_llm_provider] = lambda: FailingJudge(fails_on="")

    body = map_evidence(client, seeded.thesis_id, {"run_id": run_id, "max_pairs": 50})

    assert body.json()["phase"] == "done"
    assert (body.json()["done"], body.json()["failed"]) == (7, 7)
    assert body.json()["changed_assumptions"] == []


def test_the_route_names_no_changes_while_judging(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]

    body = map_evidence(client, seeded.thesis_id, {"run_id": run_id, "max_pairs": 6})

    assert (body.json()["phase"], body.json()["done"]) == ("judging", 6)
    assert body.json()["changed_assumptions"] is None
