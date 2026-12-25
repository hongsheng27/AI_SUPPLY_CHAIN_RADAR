"""Judging steps: POST /theses/{id}/map-evidence with a run_id (week-10.md
§1.4 step 4, §2.5).

Builds on the opening tests' seed: two assumptions over four current signals,
one pair judged before the run. With semantic_top_k=1 the run owes three
pairs: HBM assumption x micron, x dram, then power assumption x micron.
Everything runs on an in-memory database with stand-in providers; traces go
to a temporary folder.
"""

import json
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.prompts.map_thesis_impact import THESIS_IMPACT_PROMPT_TEMPLATE
from backend.app.ai.providers.base import ProviderUnavailableError
from backend.app.api.dependencies import (
    get_db,
    get_embedding_provider,
    get_llm_provider,
)
from backend.app.api.routes.theses import one_step_at_a_time
from backend.app.core.database import ROOT_DIR, Base
from backend.app.main import app
from backend.app.models import (
    InvestmentThesis,
    PipelineRun,
    PromptVersion,
    ThesisImpact,
)
from backend.app.services.theses import evidence_mapping_service
from backend.app.services.theses.evidence_mapping_service import (
    JudgeUnavailableError,
    RunNotFoundError,
    StepRefusedError,
    judge_next_pairs,
    pending_pairs,
    repo_path,
    stored_path,
)
from backend.app.services.theses.judge import store_thesis_impact
from backend.tests.ledger_builders import make_ledger, make_plan
from backend.tests.test_evidence_mapping_open import (
    CONFIRM_PROVIDER_ACTION,
    TABLES,
    CountingJudge,
    Seeded,
    open_run,
    runs,
    seed,
)
from backend.tests.test_retrieval_v1 import KeywordEmbeddings


class FailingJudge(CountingJudge):
    """Fails every pair whose prompt holds the given text."""

    def __init__(self, fails_on: str) -> None:
        super().__init__()
        self.fails_on = fails_on

    def generate_tool_input(self, **kwargs: Any) -> dict[str, Any]:
        reply = super().generate_tool_input(**kwargs)
        if self.fails_on in kwargs["prompt"]:
            raise RuntimeError("the judge timed out")
        return reply


# What a provider raises when its service gives no answer. Which SDK errors
# become one is test_claude_provider's business.
PROVIDER_ERRORS = {
    "connection": ProviderUnavailableError(
        "DeepInfra gave no answer (APIConnectionError: Connection error.)."
    ),
    "payment": ProviderUnavailableError(
        "DeepInfra gave no answer (APIStatusError: Payment Required)."
    ),
}


class UnreachableJudge(CountingJudge):
    """Answers until the given call, where the provider raises instead."""

    def __init__(self, error: Exception, on_call: int) -> None:
        super().__init__()
        self.error = error
        self.on_call = on_call

    def generate_tool_input(self, **kwargs: Any) -> dict[str, Any]:
        reply = super().generate_tool_input(**kwargs)
        if self.calls == self.on_call:
            raise self.error
        return reply


class Crash(BaseException):
    """Stands in for the process dying mid-step: no except Exception stops it."""


class CrashingJudge(CountingJudge):
    def __init__(self, crash_on_call: int) -> None:
        super().__init__()
        self.crash_on_call = crash_on_call

    def generate_tool_input(self, **kwargs: Any) -> dict[str, Any]:
        reply = super().generate_tool_input(**kwargs)
        if self.calls == self.crash_on_call:
            raise Crash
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


def register_judge_prompt(
    db: Session, text: str = THESIS_IMPACT_PROMPT_TEMPLATE
) -> int:
    version = PromptVersion(
        name="map_thesis_impact",
        version="v",
        task_type="thesis_impact",
        prompt_text=text,
    )
    db.add(version)
    db.commit()
    return version.id


def opened_run(db: Session, seeded: Seeded, **kwargs: Any) -> int:
    """Open a run and commit it, as the route does."""

    run_id = open_run(db, seeded, **kwargs).run.id
    db.commit()
    return run_id


def step(
    db: Session,
    seeded: Seeded,
    run_id: int,
    provider: CountingJudge,
    max_pairs: int = 10,
    **kwargs: Any,
) -> Any:
    return judge_next_pairs(
        db=db,
        thesis=db.get(InvestmentThesis, seeded.thesis_id),
        run_id=run_id,
        provider=provider,
        max_pairs=max_pairs,
        **kwargs,
    )


def judged_pairs(db: Session) -> list[tuple[int, int]]:
    return [
        (impact.assumption_id, impact.signal_id)
        for impact in db.scalars(select(ThesisImpact).order_by(ThesisImpact.id))
    ]


def trace_lines(trace_dir: Path, run_id: int, event: str) -> list[dict[str, Any]]:
    [path] = (trace_dir / "memory").glob(f"run-{run_id}-*.jsonl")
    lines = path.read_text().splitlines()
    return [entry for line in lines if (entry := json.loads(line))["event"] == event]


def owed(seeded: Seeded) -> list[tuple[int, int]]:
    """The three pairs the run owes, in the order the steps judge them."""

    signal = seeded.signals
    return [
        (seeded.hbm_assumption, signal["micron"]),
        (seeded.hbm_assumption, signal["dram"]),
        (seeded.power_assumption, signal["micron"]),
    ]


# --- the service ----------------------------------------------------------------


def test_a_step_judges_the_pairs_the_run_owes_in_order(
    db: Session, trace_dir: Path
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    prompt_id = register_judge_prompt(db)
    judge = CountingJudge()

    result = step(db, seeded, run_id, judge)

    signal = seeded.signals
    hbm, power = str(seeded.hbm_assumption), str(seeded.power_assumption)
    ledger = db.get(PipelineRun, run_id).run_metadata
    assert judge.calls == 3
    assert judged_pairs(db) == [(seeded.hbm_assumption, signal["hbm"]), *owed(seeded)]
    assert (result.judged, result.failed, result.remaining) == (3, 0, 0)
    assert ledger["assumptions"][hbm]["retrieval_v1"]["judged"] == 2
    assert ledger["assumptions"][power]["retrieval_v1"]["judged"] == 1
    assert ledger["totals"] == {
        "planned": 3,
        "judged": 3,
        "skipped_existing": 1,
        "failed": 0,
    }
    # Nothing is left, so the same step closed the run.
    assert result.run.status == "success"
    # A run opened before the prompt was recorded takes the version that judged.
    assert ledger["prompt_version_ids"] == {"thesis_impact": prompt_id}

    pairs = trace_lines(trace_dir, run_id, "pair")
    calls = trace_lines(trace_dir, run_id, "llm_call")
    assert [(line["assumption_id"], line["signal_id"]) for line in pairs] == owed(
        seeded
    )
    assert {(line["outcome"], line["impact"]) for line in pairs} == {
        ("judged", "support")
    }
    assert [(line["task"], line["ok"]) for line in calls] == [("judge", True)] * 3
    assert {line["prompt_version_id"] for line in calls} == {prompt_id}
    assert {line["model"] for line in calls} == {"claude-sonnet-5"}


def test_max_pairs_bounds_a_step_and_a_resent_step_judges_nothing_twice(
    db: Session,
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = CountingJudge()

    first = step(db, seeded, run_id, judge, max_pairs=2)
    assert (judge.calls, first.judged, first.remaining) == (2, 2, 1)
    assert judged_pairs(db)[1:] == owed(seeded)[:2]

    second = step(db, seeded, run_id, judge, max_pairs=2)
    assert (judge.calls, second.judged, second.remaining) == (3, 1, 0)

    again = step(db, seeded, run_id, judge, max_pairs=2)
    assert (judge.calls, again.judged, again.remaining) == (3, 0, 0)
    assert len(judged_pairs(db)) == 4
    assert db.get(PipelineRun, run_id).run_metadata["totals"]["judged"] == 3


def test_a_pair_judged_elsewhere_during_the_run_is_not_judged_again(
    db: Session,
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    assumption_id, signal_id = owed(seeded)[0]
    db.add(
        ThesisImpact(
            thesis_id=seeded.thesis_id,
            assumption_id=assumption_id,
            signal_id=signal_id,
            impact="weaken",
            impact_weight="low",
        )
    )
    db.commit()
    judge = CountingJudge()

    result = step(db, seeded, run_id, judge)

    assert judge.calls == 2
    assert (result.judged, result.remaining) == (2, 0)


def test_a_failed_pair_is_counted_left_out_and_not_tried_again(
    db: Session, trace_dir: Path
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = FailingJudge(fails_on="DRAM prices")

    result = step(db, seeded, run_id, judge)

    hbm = str(seeded.hbm_assumption)
    dram = seeded.signals["dram"]
    ledger = db.get(PipelineRun, run_id).run_metadata
    plan = ledger["assumptions"][hbm]["retrieval_v1"]
    # The failure does not stop the step: the pair after it is judged.
    assert judge.calls == 3
    assert (result.judged, result.failed, result.remaining) == (2, 1, 0)
    assert (seeded.hbm_assumption, dram) not in judged_pairs(db)
    assert (plan["judged"], plan["failed"], plan["failed_ids"]) == (1, 1, [dram])
    assert ledger["totals"]["failed"] == 1

    failed_pair = trace_lines(trace_dir, run_id, "pair")[1]
    failed_call = trace_lines(trace_dir, run_id, "llm_call")[1]
    assert (failed_pair["signal_id"], failed_pair["outcome"]) == (dram, "failed")
    assert failed_pair["impact"] is None
    assert failed_call["ok"] is False
    assert "the judge timed out" in failed_call["error"]

    again = step(db, seeded, run_id, CountingJudge())
    assert (again.judged, again.failed, again.remaining) == (0, 0, 0)


@pytest.mark.parametrize("error", PROVIDER_ERRORS.values(), ids=PROVIDER_ERRORS)
def test_a_provider_that_gives_no_answer_stops_the_step_and_owes_the_pair(
    db: Session, trace_dir: Path, error: Exception
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = UnreachableJudge(error, on_call=2)

    with pytest.raises(JudgeUnavailableError) as raised:
        step(db, seeded, run_id, judge)
    assert str(error) in str(raised.value)

    # The pair before it is saved; the step asked about no pair after it.
    run = db.get(PipelineRun, run_id)
    db.refresh(run)
    totals = run.run_metadata["totals"]
    pairs = trace_lines(trace_dir, run_id, "pair")
    assert judge.calls == 2
    assert run.status == "running"
    assert (totals["judged"], totals["failed"]) == (1, 0)
    assert [pair["outcome"] for pair in pairs] == ["judged"]
    assert trace_lines(trace_dir, run_id, "llm_call")[1]["ok"] is False

    # Not counted as failed, so the next step judges it.
    rest = step(db, seeded, run_id, CountingJudge())
    assert (rest.judged, rest.failed, rest.remaining) == (2, 0, 0)
    assert judged_pairs(db)[-3:] == owed(seeded)


def test_a_step_takes_no_new_pair_once_its_time_is_up(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = CountingJudge()
    # Each reading of the clock is a minute after the one before.
    minutes = iter(range(0, 600, 60))

    result = step(
        db,
        seeded,
        run_id,
        judge,
        time_budget_seconds=90,
        clock=lambda: next(minutes),
    )

    # The clock reads 0 at the start, 60 before the second pair, 120 before the
    # third: past 90, so the third waits for the next step.
    assert judge.calls == 2
    assert (result.judged, result.failed, result.remaining) == (2, 0, 1)

    # With no time at all, a step still judges one pair.
    last = step(db, seeded, run_id, judge, time_budget_seconds=0)
    assert (last.judged, last.remaining) == (1, 0)
    assert last.closed


def test_a_pair_that_fails_after_writing_leaves_nothing_behind(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    dram = seeded.signals["dram"]

    def write_then_fail(**kwargs: Any) -> ThesisImpact:
        impact = store_thesis_impact(**kwargs)
        if kwargs["signal"].id == dram:
            raise RuntimeError("failed after the impact was written")
        return impact

    monkeypatch.setattr(
        evidence_mapping_service, "store_thesis_impact", write_then_fail
    )

    result = step(db, seeded, run_id, CountingJudge())

    assert (result.judged, result.failed) == (2, 1)
    assert (seeded.hbm_assumption, dram) not in judged_pairs(db)
    assert len(judged_pairs(db)) == 3


def test_each_pair_is_saved_before_the_next_call(db: Session, engine: Engine) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)

    with pytest.raises(Crash):
        step(db, seeded, run_id, CrashingJudge(crash_on_call=2))

    # What a fresh connection sees, as the next request would.
    db.rollback()
    with Session(engine) as fresh:
        assert judged_pairs(fresh)[1:] == owed(seeded)[:1]
        totals = fresh.get(PipelineRun, run_id).run_metadata["totals"]
        assert (totals["judged"], totals["failed"]) == (1, 0)


def test_a_step_needs_at_least_one_pair(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)

    with pytest.raises(ValueError, match="at least 1"):
        step(db, seeded, run_id, CountingJudge(), max_pairs=0)


def test_a_run_of_another_thesis_or_kind_is_not_found(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    other = InvestmentThesis(title="Other", status="confirmed")
    # Names this thesis, so only its kind tells it apart.
    extraction = PipelineRun(
        run_type="something_else",
        status="running",
        run_metadata={"thesis_id": seeded.thesis_id},
    )
    db.add_all([other, extraction])
    db.commit()
    judge = CountingJudge()

    for thesis_id, missing_run in (
        (other.id, run_id),
        (seeded.thesis_id, extraction.id),
        (seeded.thesis_id, 999),
    ):
        with pytest.raises(RunNotFoundError):
            judge_next_pairs(
                db=db,
                thesis=db.get(InvestmentThesis, thesis_id),
                run_id=missing_run,
                provider=judge,
                max_pairs=10,
            )

    assert judge.calls == 0


@pytest.mark.parametrize("closed_status", ["failed", "cancelled"])
def test_a_closed_run_judges_nothing(db: Session, closed_status: str) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    db.get(PipelineRun, run_id).status = closed_status
    db.commit()
    judge = CountingJudge()

    with pytest.raises(StepRefusedError, match=closed_status):
        step(db, seeded, run_id, judge)

    assert judge.calls == 0


def assert_closed_as_failed(db: Session, run_id: int, reason: str) -> None:
    db.expire_all()
    run = db.get(PipelineRun, run_id)
    assert run.status == "failed"
    assert run.ended_at is not None
    assert reason in run.error_message


def test_a_thesis_no_longer_confirmed_closes_its_run(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    db.get(InvestmentThesis, seeded.thesis_id).status = "archived"
    db.commit()
    judge = CountingJudge()

    with pytest.raises(StepRefusedError, match="archived"):
        step(db, seeded, run_id, judge)

    assert judge.calls == 0
    assert_closed_as_failed(db, run_id, "archived")


def test_another_model_closes_the_run(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = CountingJudge()
    judge.model = "another-model"

    with pytest.raises(StepRefusedError, match="another-model"):
        step(db, seeded, run_id, judge)

    assert judge.calls == 0
    assert_closed_as_failed(db, run_id, "claude-sonnet-5")


def test_another_thinking_budget_closes_the_run(db: Session) -> None:
    seeded = seed(db)
    reasoning = CountingJudge()
    reasoning.thinking_budget = 2048
    run_id = open_run(db, seeded, provider=reasoning).run.id
    db.commit()
    register_judge_prompt(db)

    assert db.get(PipelineRun, run_id).run_metadata["thinking_budget"] == 2048

    plain = CountingJudge()
    plain.thinking_budget = 0
    with pytest.raises(StepRefusedError, match="thinking budget of 2048"):
        step(db, seeded, run_id, plain)

    assert plain.calls == 0
    assert_closed_as_failed(db, run_id, "this request's is 0")


def test_an_unrecorded_judge_prompt_waits_without_closing_the_run(
    db: Session,
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    # Only some other text is recorded, not the template in code.
    register_judge_prompt(db, "an older template")
    judge = CountingJudge()

    with pytest.raises(StepRefusedError, match="register_prompt_version"):
        step(db, seeded, run_id, judge)

    assert judge.calls == 0
    assert db.get(PipelineRun, run_id).status == "running"
    assert db.get(PipelineRun, run_id).run_metadata["prompt_version_ids"] == {
        "thesis_impact": None
    }

    prompt_id = register_judge_prompt(db)
    assert step(db, seeded, run_id, judge).judged == 3
    assert db.get(PipelineRun, run_id).run_metadata["prompt_version_ids"] == {
        "thesis_impact": prompt_id
    }


def test_a_judge_prompt_changed_since_opening_closes_the_run(db: Session) -> None:
    seeded = seed(db)
    register_judge_prompt(db, "the template when the run opened")
    run_id = opened_run(db, seeded)
    ledger = db.get(PipelineRun, run_id).run_metadata
    db.get(PipelineRun, run_id).run_metadata = {
        **ledger,
        "prompt_version_ids": {"thesis_impact": 1},
    }
    db.commit()
    current = register_judge_prompt(db)
    judge = CountingJudge()

    with pytest.raises(StepRefusedError, match=f"prompt version 1, now {current}"):
        step(db, seeded, run_id, judge)

    assert judge.calls == 0
    assert_closed_as_failed(db, run_id, "template changed")


def test_pending_pairs_skips_judged_failed_and_repeated_pairs() -> None:
    ledger = make_ledger(
        assumptions={
            12: {"retrieval_v1": make_plan(candidate_ids=[5, 6])},
            3: {
                "retrieval_v1": make_plan(candidate_ids=[7, 8, 9]),
                "agent_v1": make_plan(candidate_ids=[8, 9, 10], failed_ids=[9]),
            },
        }
    )

    pairs = pending_pairs(ledger, judged={(3, 7): 1})

    # Assumption 3 before 12, compared as numbers; 8 once; 9 failed under
    # the second strategy and is not tried under the first either.
    assert pairs == [
        (3, "retrieval_v1", 8),
        (3, "agent_v1", 10),
        (12, "retrieval_v1", 5),
        (12, "retrieval_v1", 6),
    ]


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
) -> Any:
    return client.post(
        f"/theses/{thesis_id}/map-evidence",
        json=body,
        headers=CONFIRM_PROVIDER_ACTION,
    )


def test_the_route_judges_one_step_at_a_time(
    client: TestClient, db: Session, judge: CountingJudge
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]

    first = map_evidence(client, seeded.thesis_id, {"run_id": run_id, "max_pairs": 2})

    assert first.status_code == 200, first.text
    # Thirty semantic hits reach all four signals: seven pairs owed.
    assert first.json() == {
        "run_id": run_id,
        "phase": "judging",
        "done": 2,
        "total": 7,
        "failed": 0,
        "changed_assumptions": None,
        "agent": None,
    }
    assert judge.calls == 2

    rest = map_evidence(client, seeded.thesis_id, {"run_id": run_id, "max_pairs": 50})
    assert (rest.json()["done"], rest.json()["total"]) == (7, 7)
    assert judge.calls == 7
    assert [run.status for run in runs(db)] == ["success"]


def test_the_route_reports_failed_pairs(client: TestClient, db: Session) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    app.dependency_overrides[get_llm_provider] = lambda: FailingJudge("PCB")

    body = map_evidence(client, seeded.thesis_id, {"run_id": run_id}).json()

    # PCB lead times reaches both assumptions through the semantic channel.
    assert (body["done"], body["total"], body["failed"]) == (7, 7, 2)


def test_the_route_does_not_find_another_thesis_run(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    other = InvestmentThesis(title="Other", status="confirmed")
    db.add(other)
    db.commit()

    response = map_evidence(client, other.id, {"run_id": run_id})

    assert response.status_code == 404


def test_the_route_refuses_a_step_it_cannot_take(
    client: TestClient, db: Session, judge: CountingJudge
) -> None:
    seeded = seed(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]

    unrecorded = map_evidence(client, seeded.thesis_id, {"run_id": run_id})
    assert unrecorded.status_code == 409
    assert "register_prompt_version" in unrecorded.json()["detail"]

    register_judge_prompt(db)
    judge.model = "another-model"
    switched = map_evidence(client, seeded.thesis_id, {"run_id": run_id})
    assert switched.status_code == 409

    # The run was closed, so the thesis can open a new one.
    judge.model = "claude-sonnet-5"
    assert map_evidence(client, seeded.thesis_id).status_code == 200
    assert [run.status for run in runs(db)] == ["failed", "running"]
    assert judge.calls == 0


def test_the_route_takes_one_step_of_a_thesis_at_a_time(
    client: TestClient, db: Session, judge: CountingJudge
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)

    # As if a step sent from another tab were still running.
    with one_step_at_a_time(seeded.thesis_id):
        opening = map_evidence(client, seeded.thesis_id)

    assert opening.status_code == 409
    assert "still running" in opening.json()["detail"]
    assert runs(db) == []

    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]

    with one_step_at_a_time(seeded.thesis_id):
        judging = map_evidence(client, seeded.thesis_id, {"run_id": run_id})

    assert judging.status_code == 409
    assert judge.calls == 0

    # Once that step has finished, the next one goes ahead.
    after = map_evidence(client, seeded.thesis_id, {"run_id": run_id})
    assert after.status_code == 200, after.text
    assert judge.calls == 7


def test_the_route_reports_a_provider_that_gives_no_answer(
    client: TestClient, db: Session
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    app.dependency_overrides[get_llm_provider] = lambda: UnreachableJudge(
        PROVIDER_ERRORS["connection"], on_call=1
    )

    response = map_evidence(client, seeded.thesis_id, {"run_id": run_id})

    assert response.status_code == 502
    assert "stays open" in response.json()["detail"]
    assert [run.status for run in runs(db)] == ["running"]


def test_a_ledger_path_is_read_back_from_the_repo_root(tmp_path: Path) -> None:
    inside = ROOT_DIR / "outputs" / "traces" / "memory" / "run-1-1a2b3c4d.jsonl"

    # Relative in the ledger, so a step started from another folder finds it.
    assert repo_path(inside) == "outputs/traces/memory/run-1-1a2b3c4d.jsonl"
    assert stored_path(repo_path(inside)) == inside
    outside = tmp_path / "run-1-1a2b3c4d.jsonl"
    assert stored_path(repo_path(outside)) == outside
