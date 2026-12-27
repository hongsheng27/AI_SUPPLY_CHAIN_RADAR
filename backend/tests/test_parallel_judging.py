"""Judging several pairs at once (收尾 3, week-10.md §2.5).

Uses the judging tests' seed: the run owes three pairs, HBM assumption x
micron, x dram, then power assumption x micron. The fake judges here wait for
one another at a barrier, so a test that needs calls in flight together fails
at the barrier's timeout, and does not hang, when they come one at a time.
"""

import threading
from collections.abc import Generator
from pathlib import Path
from typing import Any, ClassVar

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.providers.base import LLMProvider
from backend.app.ai.providers.claude_provider import ClaudeProvider
from backend.app.api.dependencies import (
    get_db,
    get_embedding_provider,
    get_llm_provider,
)
from backend.app.core.config import get_settings
from backend.app.core.database import Base
from backend.app.main import app
from backend.app.models import ExtractedSignal, PipelineRun
from backend.app.services.theses import evidence_mapping_service
from backend.app.services.theses.evidence_mapping_service import JudgeUnavailableError
from backend.tests.test_evidence_mapping_judging import (
    PROVIDER_ERRORS,
    judged_pairs,
    map_evidence,
    opened_run,
    owed,
    register_judge_prompt,
    step,
    trace_lines,
)
from backend.tests.test_evidence_mapping_open import (
    TABLES,
    CountingJudge,
    runs,
    seed,
)
from backend.tests.test_retrieval_v1 import KeywordEmbeddings

BARRIER_TIMEOUT_SECONDS = 5


def which_pair(prompt: str) -> str:
    """Names the seed's owed pair a judge prompt is about."""

    if "DRAM prices" in prompt:
        return "hbm x dram"
    if "Power limits" in prompt:
        return "power x micron"
    return "hbm x micron"


class MeetingJudge(CountingJudge):
    """Answers only once the given number of calls are in flight together.

    With fails_on, the provider fails on that pair, and the others answer
    only after it has failed, so the step sees the failure first.
    """

    def __init__(self, parties: int, fails_on: str | None = None) -> None:
        super().__init__()
        self.barrier = threading.Barrier(parties, timeout=BARRIER_TIMEOUT_SECONDS)
        self.fails_on = fails_on
        self.failed = threading.Event()
        self.asked: list[str] = []
        self.lock = threading.Lock()

    def generate_tool_input(self, **kwargs: Any) -> dict[str, Any]:
        with self.lock:
            self.calls += 1
            self.asked.append(which_pair(kwargs["prompt"]))
        self.barrier.wait()
        if self.fails_on is not None:
            if self.fails_on in kwargs["prompt"]:
                self.failed.set()
                raise PROVIDER_ERRORS["connection"]
            self.failed.wait(BARRIER_TIMEOUT_SECONDS)
            # Long enough for the step to see the failure before this answer.
            threading.Event().wait(0.2)
        return super(CountingJudge, self).generate_tool_input(**kwargs)


class UsageJudge(MeetingJudge):
    """Reports a usage of its own for each pair, as a real provider does, and
    copies itself per thread the way LLMProvider does by default."""

    USAGE: ClassVar[dict[str, int]] = {
        "hbm x micron": 100,
        "hbm x dram": 200,
        "power x micron": 300,
    }

    def for_thread(self) -> LLMProvider:
        return LLMProvider.for_thread(self)

    def generate_tool_input(self, **kwargs: Any) -> dict[str, Any]:
        # Left on the provider before the others answer, so a provider shared
        # between threads would report whichever call wrote last.
        self.last_usage = {
            "input_tokens": self.USAGE[which_pair(kwargs["prompt"])],
            "output_tokens": 1,
        }
        return super().generate_tool_input(**kwargs)


class FirstFailsJudge(CountingJudge):
    """The provider fails on the first pair; the second answers only after."""

    def __init__(self) -> None:
        super().__init__()
        self.asked: list[str] = []
        self.lock = threading.Lock()
        self.failed = threading.Event()

    def generate_tool_input(self, **kwargs: Any) -> dict[str, Any]:
        pair = which_pair(kwargs["prompt"])
        with self.lock:
            self.calls += 1
            self.asked.append(pair)
        if pair == "hbm x micron":
            self.failed.set()
            raise PROVIDER_ERRORS["connection"]
        self.failed.wait(BARRIER_TIMEOUT_SECONDS)
        # Long enough for the step to see the failure before this answer.
        threading.Event().wait(0.2)
        return super(CountingJudge, self).generate_tool_input(**kwargs)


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


# --- the service ----------------------------------------------------------------


def test_pairs_are_judged_while_others_are_in_flight(
    db: Session, trace_dir: Path
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = MeetingJudge(parties=3)

    result = step(db, seeded, run_id, judge, workers=3)

    ledger = db.get(PipelineRun, run_id).run_metadata
    assert judge.calls == 3
    assert (result.judged, result.failed, result.remaining) == (3, 0, 0)
    assert result.run.status == "success"
    assert sorted(judged_pairs(db)[1:]) == sorted(owed(seeded))
    assert (ledger["totals"]["judged"], ledger["totals"]["failed"]) == (3, 0)
    # Every line written from the threads reads back whole.
    assert [line["ok"] for line in trace_lines(trace_dir, run_id, "llm_call")] == [
        True
    ] * 3
    pairs = trace_lines(trace_dir, run_id, "pair")
    assert sorted((line["assumption_id"], line["signal_id"]) for line in pairs) == (
        sorted(owed(seeded))
    )


def test_more_workers_than_pairs_ask_about_each_pair_once(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = MeetingJudge(parties=3)

    result = step(db, seeded, run_id, judge, max_pairs=24, workers=8)

    assert sorted(judge.asked) == ["hbm x dram", "hbm x micron", "power x micron"]
    assert (result.judged, result.remaining) == (3, 0)

    again = step(db, seeded, run_id, CountingJudge(), workers=8)
    assert (again.judged, again.failed, again.remaining) == (0, 0, 0)


def test_a_provider_failure_keeps_the_answers_in_flight_and_owes_its_pair(
    db: Session, trace_dir: Path
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = MeetingJudge(parties=3, fails_on="DRAM prices")

    with pytest.raises(JudgeUnavailableError, match="APIConnectionError"):
        step(db, seeded, run_id, judge, workers=3)

    run = db.get(PipelineRun, run_id)
    db.refresh(run)
    totals = run.run_metadata["totals"]
    dram = (seeded.hbm_assumption, seeded.signals["dram"])
    assert run.status == "running"
    # The two still in flight when the provider failed are waited for and
    # saved; the one it dropped is owed, not failed.
    assert (totals["judged"], totals["failed"]) == (2, 0)
    assert dram not in judged_pairs(db)
    calls = trace_lines(trace_dir, run_id, "llm_call")
    assert sorted(line["ok"] for line in calls) == [False, True, True]

    rest = step(db, seeded, run_id, CountingJudge(), workers=3)
    assert (rest.judged, rest.failed, rest.remaining) == (1, 0, 0)
    assert dram in judged_pairs(db)


def test_no_pair_is_sent_once_the_provider_has_failed(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = FirstFailsJudge()

    with pytest.raises(JudgeUnavailableError):
        step(db, seeded, run_id, judge, workers=2)

    # Two were in flight; the third was never asked about.
    assert sorted(judge.asked) == ["hbm x dram", "hbm x micron"]
    totals = db.get(PipelineRun, run_id).run_metadata["totals"]
    assert (totals["judged"], totals["failed"]) == (1, 0)


def test_the_time_budget_holds_with_several_workers(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = CountingJudge()
    minutes = iter(range(0, 600, 60))

    result = step(
        db,
        seeded,
        run_id,
        judge,
        workers=2,
        time_budget_seconds=90,
        clock=lambda: next(minutes),
    )

    # 0 at the start, 60 before the second pair, 120 before the third.
    assert judge.calls == 2
    assert (result.judged, result.remaining) == (2, 1)


def test_a_step_with_no_time_still_judges_one_pair(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    judge = CountingJudge()

    result = step(db, seeded, run_id, judge, workers=3, time_budget_seconds=0)

    assert judge.calls == 1
    assert (result.judged, result.remaining) == (1, 2)


def test_each_thread_reports_the_usage_of_its_own_call(
    db: Session, trace_dir: Path
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)

    step(db, seeded, run_id, UsageJudge(parties=3), workers=3)

    calls = trace_lines(trace_dir, run_id, "llm_call")
    assert sorted(line["input_tokens"] for line in calls) == [100, 200, 300]


def test_a_pair_whose_signal_is_gone_fails_without_a_call(
    db: Session, trace_dir: Path
) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    db.delete(db.get(ExtractedSignal, seeded.signals["dram"]))
    db.commit()
    judge = CountingJudge()

    result = step(db, seeded, run_id, judge, workers=3)

    # Its prompt cannot be written, so the judge is never asked about it.
    assert judge.calls == 2
    assert (result.judged, result.failed, result.remaining) == (2, 1, 0)
    assert len(trace_lines(trace_dir, run_id, "llm_call")) == 2
    outcomes = {
        line["signal_id"]: line["outcome"]
        for line in trace_lines(trace_dir, run_id, "pair")
    }
    assert outcomes[seeded.signals["dram"]] == "failed"


def test_a_step_needs_at_least_one_worker(db: Session) -> None:
    seeded = seed(db)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)

    with pytest.raises(ValueError, match="workers must be at least 1"):
        step(db, seeded, run_id, CountingJudge(), workers=0)


# --- the provider copy and the setting ------------------------------------------


def test_a_provider_copy_shares_the_client_and_keeps_its_own_usage() -> None:
    client = object()
    provider = ClaudeProvider(model="claude-sonnet-5", client=client, max_tokens=8)
    provider.last_usage = {"input_tokens": 1}

    copy = provider.for_thread()
    copy.last_usage = {"input_tokens": 2}

    assert copy is not provider
    assert copy.client is client
    assert copy.model == provider.model
    assert provider.last_usage == {"input_tokens": 1}


def test_the_mock_is_the_same_on_every_thread() -> None:
    judge = CountingJudge()

    assert judge.for_thread() is judge


def test_the_worker_count_comes_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("THESIS_JUDGE_WORKERS")
    assert get_settings().thesis_judge_workers == 8

    monkeypatch.setenv("THESIS_JUDGE_WORKERS", "16")
    assert get_settings().thesis_judge_workers == 16

    for refused in ("0", "17"):
        monkeypatch.setenv("THESIS_JUDGE_WORKERS", refused)
        with pytest.raises(ValueError, match="THESIS_JUDGE_WORKERS"):
            get_settings()


# --- the route ------------------------------------------------------------------


@pytest.fixture
def client(engine: Engine) -> Generator[TestClient, None, None]:
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db() -> Generator[Session, None, None]:
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_embedding_provider] = KeywordEmbeddings

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def test_the_route_judges_with_the_configured_workers(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    seeded = seed(db)
    register_judge_prompt(db)
    # The route's run owes seven pairs (the judging tests' route seed), all
    # in one step of the default size, and all seven must be in flight at once.
    monkeypatch.setenv("THESIS_JUDGE_WORKERS", "7")
    judge = MeetingJudge(parties=7)
    app.dependency_overrides[get_llm_provider] = lambda: judge
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]

    response = map_evidence(client, seeded.thesis_id, {"run_id": run_id})

    body = response.json()
    assert response.status_code == 200, response.text
    assert (body["done"], body["total"], body["failed"]) == (7, 7, 0)
    assert judge.calls == 7
    assert [run.status for run in runs(db)] == ["success"]
