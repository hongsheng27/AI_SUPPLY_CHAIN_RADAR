"""The agent phase of a mapping run, through POST /theses/{id}/map-evidence
(10.29, week-10.md §1.4 steps 5-7, §2.5).

Builds on the opening tests' seed. With semantic_top_k=1, round one owes
three pairs and never looks at the PCB signal, which is what the agent finds.
The provider is the mock, as both judge and agent: it judges every pair
support and replays one turn script per agent. The passage search is a fake,
since the real one needs pgvector. Nothing is billed; traces go to a
temporary folder.
"""

import copy
from collections.abc import Generator
from functools import partial
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.prompts.thesis_agent import (
    THESIS_AGENT_PROMPT_TEMPLATE,
    THESIS_AGENT_SYSTEM_PROMPT,
)
from backend.app.ai.providers.mock_provider import scripted_turn
from backend.app.ai.providers.turns import AssistantTurn, Message, UserMessage
from backend.app.api.dependencies import (
    get_db,
    get_embedding_provider,
    get_llm_provider,
)
from backend.app.api.routes import theses
from backend.app.core.database import Base
from backend.app.main import app
from backend.app.models import (
    DocumentChunk,
    PipelineRun,
    PromptVersion,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.rag.retrieval import RetrievedChunk
from backend.app.services.theses import evidence_mapping_service
from backend.app.services.theses.agent_runtime import AgentBudget
from backend.app.services.theses.agent_stage import AGENT_STRATEGY
from backend.app.services.theses.candidate_generation import RetrievalV2Strategy
from backend.app.services.theses.mapping_run_read_service import evidence_gaps
from backend.tests.test_evidence_mapping_judging import (
    judged_pairs,
    register_judge_prompt,
    trace_lines,
)
from backend.tests.test_evidence_mapping_open import (
    CONFIRM_PROVIDER_ACTION,
    TABLES,
    CountingJudge,
    Seeded,
    seed,
)
from backend.tests.test_retrieval_v1 import KeywordEmbeddings

WHY = "why-for-the-ledger-only"
SEARCHED = "searched-for-the-ledger-only"


@pytest.fixture
def engine() -> Generator[Engine, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine, tables=[*TABLES, DocumentChunk.__table__])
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


@pytest.fixture(autouse=True)
def agent_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("THESIS_AGENT", "on")
    # One semantic hit per assumption, so round one leaves the PCB signal out.
    monkeypatch.setattr(
        theses, "RetrievalV2Strategy", partial(RetrievalV2Strategy, semantic_top_k=1)
    )


@pytest.fixture
def searches(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """Stands in for the hybrid search; records the embedding provider the
    route hands it."""

    providers: list[Any] = []

    def fake_hybrid_search(db: Session, provider: Any) -> Any:
        providers.append(provider)
        return lambda query, top_k: [
            RetrievedChunk(
                chunk_id=101,
                source_document_id=1,
                source_title="t",
                source_url=None,
                published_at=None,
                chunk_index=0,
                content="Power limits new data centres.",
                score=0.5,
            )
        ]

    monkeypatch.setattr(theses, "hybrid_search", fake_hybrid_search)
    return providers


class AgentJudge(CountingJudge):
    """Judges every pair support, and runs every agent on one turn script.
    Keeps every judge prompt and every agent request it was sent."""

    def __init__(self) -> None:
        super().__init__()
        self.prompts: list[str] = []
        self.requests: list[tuple[str, list[Message]]] = []

    def generate_tool_input(self, **kwargs: Any) -> dict[str, Any]:
        self.prompts.append(kwargs["prompt"])
        return super().generate_tool_input(**kwargs)

    def complete_turn(self, *, system: str, conversation: Any, tools: Any) -> Any:
        self.requests.append((system, list(conversation)))
        return super().complete_turn(
            system=system, conversation=conversation, tools=tools
        )


def script(seeded: Seeded) -> list[AssistantTurn]:
    signal = seeded.signals
    return [
        scripted_turn("t1", "search_passages", {"query": "data centre power"}),
        scripted_turn("t2", "find_signals", {"signal_type": "demand_increase"}),
        scripted_turn(
            "t3",
            "submit_candidates",
            {
                "nominations": [
                    {"signal_id": signal["pcb"], "why": WHY},
                    {"signal_id": signal["dram"], "why": WHY},
                ],
                "passages_without_signal": [101],
                "searched": SEARCHED,
                "outcome": "nominated",
            },
        ),
    ]


@pytest.fixture
def judge() -> AgentJudge:
    return AgentJudge()


@pytest.fixture
def client(engine: Engine, judge: AgentJudge) -> Generator[TestClient, None, None]:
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


def register_agent_prompt(db: Session, text: str = THESIS_AGENT_PROMPT_TEMPLATE) -> int:
    version = PromptVersion(
        name="thesis_agent", version="v", task_type="thesis_agent", prompt_text=text
    )
    db.add(version)
    db.commit()
    return version.id


def seeded_for_agents(db: Session, judge: AgentJudge, *high: str) -> Seeded:
    """The opening seed, with the named assumptions made high importance, and
    the judge and agent prompts recorded."""

    seeded = seed(db)
    for name in high:
        db.get(
            ThesisAssumption, getattr(seeded, f"{name}_assumption")
        ).importance = "high"
    db.commit()
    register_judge_prompt(db)
    judge.turn_script = tuple(script(seeded))
    return seeded


def map_evidence(client: TestClient, thesis_id: int, run_id: int | None = None) -> Any:
    response = client.post(
        f"/theses/{thesis_id}/map-evidence",
        json={"run_id": run_id} if run_id else None,
        headers=CONFIRM_PROVIDER_ACTION,
    )
    return response


def ledger(db: Session, run_id: int) -> dict[str, Any]:
    db.expire_all()
    return db.get(PipelineRun, run_id).run_metadata


def impact_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(ThesisImpact))


# --- a whole run ----------------------------------------------------------------


def test_round_two_runs_an_agent_and_judges_what_it_found(
    client: TestClient,
    db: Session,
    judge: AgentJudge,
    searches: list[Any],
    trace_dir: Path,
) -> None:
    seeded = seeded_for_agents(db, judge, "power")
    agent_prompt = register_agent_prompt(db)
    signal = seeded.signals
    power = str(seeded.power_assumption)

    opened = map_evidence(client, seeded.thesis_id).json()
    run_id = opened["run_id"]
    round_one = map_evidence(client, seeded.thesis_id, run_id)
    impacts_before_agent = impact_count(db)
    agent_step = map_evidence(client, seeded.thesis_id, run_id)
    impacts_after_agent = impact_count(db)
    last = map_evidence(client, seeded.thesis_id, run_id)

    assert opened["phase"] == "judging"
    # Round one is done, and the power assumption is supported at high
    # importance: an agent looks for weaken.
    assert round_one.json() == {
        "run_id": run_id,
        "phase": "agent",
        "done": 3,
        "total": 3,
        "failed": 0,
        "changed_assumptions": None,
        "agent": {"planned": True, "ran": 0, "queued": 1},
    }
    # The agent wrote nothing; its two nominations are now owed.
    assert impacts_after_agent == impacts_before_agent
    assert agent_step.json()["phase"] == "judging"
    assert (agent_step.json()["done"], agent_step.json()["total"]) == (3, 5)
    assert last.status_code == 200, last.text
    assert last.json()["phase"] == "done"
    assert (last.json()["done"], last.json()["total"]) == (5, 5)
    assert judged_pairs(db)[-2:] == [
        (seeded.power_assumption, signal["pcb"]),
        (seeded.power_assumption, signal["dram"]),
    ]

    recorded = ledger(db, run_id)
    assert recorded["prompt_version_ids"]["thesis_agent"] == agent_prompt
    assert recorded["agent"]["queue"] == []
    assert recorded["agent"]["skipped"] == {str(seeded.hbm_assumption): "no_trigger"}
    plan = recorded["assumptions"][power][AGENT_STRATEGY]
    assert plan["candidate_ids"] == [signal["pcb"], signal["dram"]]
    assert (plan["judged"], plan["failed"]) == (2, 0)
    assert (plan["mode"], plan["look_for"], plan["stop_reason"]) == (
        "seek_counter",
        "weaken",
        "submitted",
    )
    assert plan["whys"] == {str(signal["pcb"]): WHY, str(signal["dram"]): WHY}
    assert plan["passages_without_signal"] == [101]
    # What a later run compares before it looks into this assumption again.
    looked_with = plan["looked_with"]
    assert looked_with["signal_pool"] == recorded["signal_pool"]["fingerprint"]
    assert looked_with["chunks"] == recorded["agent"]["chunk_fingerprint"]
    assert (looked_with["prompt_version_id"], looked_with["model"]) == (
        agent_prompt,
        recorded["model"],
    )
    assert looked_with["budget"] == recorded["strategies"][AGENT_STRATEGY]
    assert (looked_with["mode"], looked_with["look_for"]) == ("seek_counter", "weaken")
    assert recorded["totals"]["planned"] == 5
    assert db.get(PipelineRun, run_id).status == "success"


def test_the_agent_is_told_its_assumption_and_the_judge_never_sees_why(
    client: TestClient, db: Session, judge: AgentJudge, searches: list[Any]
) -> None:
    seeded = seeded_for_agents(db, judge, "power")
    register_agent_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    for _ in range(3):
        map_evidence(client, seeded.thesis_id, run_id)

    system, conversation = judge.requests[0]
    opening = conversation[0]
    assert system == THESIS_AGENT_SYSTEM_PROMPT
    assert isinstance(opening, UserMessage)
    assert opening.text.startswith("Assumption: Power limits data centres.")
    assert (
        "Mode: seek_counter\nLook for: weaken\nLimits: 8 turns, 16 tool calls"
    ) in opening.text
    assert f"- support, signal {seeded.signals['micron']}: power" in opening.text
    # The judge saw the agent's pairs, but none of the agent's own words.
    assert len(judge.prompts) == 5
    assert not any(WHY in prompt or SEARCHED in prompt for prompt in judge.prompts)
    # search_passages ran on the route's embedding provider (each step builds
    # the search; only an agent step uses it).
    assert {type(provider) for provider in searches} == {KeywordEmbeddings}


def test_the_trace_records_the_agent(
    client: TestClient,
    db: Session,
    judge: AgentJudge,
    searches: list[Any],
    trace_dir: Path,
) -> None:
    seeded = seeded_for_agents(db, judge, "power")
    register_agent_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    for _ in range(3):
        map_evidence(client, seeded.thesis_id, run_id)

    [stop] = trace_lines(trace_dir, run_id, "agent_stop")
    agent_candidates = [
        line
        for line in trace_lines(trace_dir, run_id, "candidates")
        if line["strategy"].startswith(AGENT_STRATEGY)
    ]
    assert (stop["assumption_id"], stop["stop_reason"]) == (
        seeded.power_assumption,
        "submitted",
    )
    assert (stop["nominated"], stop["accepted"]) == (2, 2)
    assert [line["strategy"] for line in agent_candidates] == ["agent_v1/seek_counter"]
    assert [line["name"] for line in trace_lines(trace_dir, run_id, "tool_call")] == [
        "search_passages",
        "find_signals",
        "submit_candidates",
    ]
    assert len(trace_lines(trace_dir, run_id, "pair")) == 5


def test_each_agents_nominations_are_judged_before_the_next_agent_runs(
    client: TestClient, db: Session, judge: AgentJudge, searches: list[Any]
) -> None:
    seeded = seeded_for_agents(db, judge, "hbm", "power")
    register_agent_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]

    phases = [
        map_evidence(client, seeded.thesis_id, run_id).json()["phase"] for _ in range(5)
    ]

    assert phases == ["agent", "judging", "agent", "judging", "done"]
    plans = ledger(db, run_id)["assumptions"]
    hbm = plans[str(seeded.hbm_assumption)][AGENT_STRATEGY]
    # Round one judged DRAM for the HBM assumption, so that nomination is dropped.
    assert hbm["candidate_ids"] == [seeded.signals["pcb"]]
    assert hbm["rejected"] == [
        {"signal_id": seeded.signals["dram"], "reason": "already_judged"}
    ]
    assert (
        len(plans[str(seeded.power_assumption)][AGENT_STRATEGY]["candidate_ids"]) == 2
    )


def test_the_runs_page_and_the_gap_explanation_read_the_agents_plan(
    client: TestClient, db: Session, judge: AgentJudge, searches: list[Any]
) -> None:
    seeded = seeded_for_agents(db, judge, "power")
    register_agent_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    for _ in range(3):
        map_evidence(client, seeded.thesis_id, run_id)

    runs = client.get(f"/theses/{seeded.thesis_id}/runs")
    gaps = evidence_gaps(db, seeded.thesis_id, [seeded.power_assumption])

    assert runs.status_code == 200, runs.text
    [summary] = runs.json()["items"]
    assert summary["strategies"][AGENT_STRATEGY]["mixed_k"] == 2
    assert summary["totals"]["planned"] == 5
    scans = {scan.strategy: scan for scan in gaps[seeded.power_assumption].scans}
    assert (scans[AGENT_STRATEGY].candidates, scans[AGENT_STRATEGY].judged) == (2, 2)
    assert scans[AGENT_STRATEGY].channel_counts == {"agent": 2}


# --- when the agent cannot help -------------------------------------------------------


def test_with_the_switch_off_a_run_has_no_agent_phase(
    client: TestClient, db: Session, judge: AgentJudge, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("THESIS_AGENT", "off")
    seeded = seeded_for_agents(db, judge, "hbm", "power")
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]

    body = map_evidence(client, seeded.thesis_id, run_id).json()

    assert body["phase"] == "done"
    assert "agent" not in ledger(db, run_id)
    assert judge.requests == []


def test_an_agent_step_waits_until_the_agent_prompt_is_recorded(
    client: TestClient, db: Session, judge: AgentJudge, searches: list[Any]
) -> None:
    seeded = seeded_for_agents(db, judge, "power")
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    assert map_evidence(client, seeded.thesis_id, run_id).json()["phase"] == "agent"

    refused = map_evidence(client, seeded.thesis_id, run_id)

    assert refused.status_code == 409
    assert "register_prompt_version --all" in refused.json()["detail"]
    assert judge.requests == []
    assert ledger(db, run_id)["agent"]["queue"] != []
    assert db.get(PipelineRun, run_id).status == "running"

    prompt_id = register_agent_prompt(db)
    retried = map_evidence(client, seeded.thesis_id, run_id)

    assert retried.json()["phase"] == "judging"
    assert ledger(db, run_id)["prompt_version_ids"]["thesis_agent"] == prompt_id


def test_a_run_whose_agent_prompt_changed_is_closed(
    client: TestClient, db: Session, judge: AgentJudge, searches: list[Any]
) -> None:
    seeded = seeded_for_agents(db, judge, "power")
    register_agent_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    map_evidence(client, seeded.thesis_id, run_id)
    register_agent_prompt(db)  # a newer recording of the template in code

    refused = map_evidence(client, seeded.thesis_id, run_id)

    assert refused.status_code == 409
    assert "agent template changed" in refused.json()["detail"]
    assert judge.requests == []
    db.expire_all()
    assert db.get(PipelineRun, run_id).status == "failed"


class BrokenAgent(AgentJudge):
    def complete_turn(self, **kwargs: Any) -> Any:
        raise RuntimeError("the provider refused the agent")


def test_an_agent_that_fails_keeps_round_ones_result_and_says_why(
    client: TestClient, db: Session, searches: list[Any]
) -> None:
    broken = BrokenAgent()
    app.dependency_overrides[get_llm_provider] = lambda: broken
    seeded = seeded_for_agents(db, broken, "power")
    register_agent_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    map_evidence(client, seeded.thesis_id, run_id)
    judged_before = judged_pairs(db)

    body = map_evidence(client, seeded.thesis_id, run_id).json()

    assert body["phase"] == "done"
    assert judged_pairs(db) == judged_before
    plan = ledger(db, run_id)["assumptions"][str(seeded.power_assumption)][
        AGENT_STRATEGY
    ]
    assert plan["stop_reason"] == "provider_error"
    assert "the provider refused the agent" in plan["error"]
    assert plan["candidate_ids"] == []


def record_budget(db: Session, run_id: int, **params: int) -> None:
    """Change the agent budget a run recorded when it opened."""

    run = db.get(PipelineRun, run_id)
    # A copy: a change made inside the JSON is not saved.
    updated = copy.deepcopy(ledger(db, run_id))
    updated["strategies"][AGENT_STRATEGY].update(params)
    run.run_metadata = updated
    db.commit()


@pytest.mark.parametrize(
    ("params", "stop_reason", "tool_errors"),
    [
        # One turn: the script searches in it, and no turn is left to submit.
        ({"max_turns": 1}, "budget_exhausted", 0),
        # Two nominations over a cap of one: the submit is refused, and the
        # script has no turn left to try again.
        ({"max_nominations": 1}, "provider_error", 1),
    ],
)
def test_an_agent_works_under_the_budget_its_run_recorded(
    client: TestClient,
    db: Session,
    judge: AgentJudge,
    searches: list[Any],
    params: dict[str, int],
    stop_reason: str,
    tool_errors: int,
) -> None:
    seeded = seeded_for_agents(db, judge, "power")
    register_agent_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    record_budget(db, run_id, **params)
    map_evidence(client, seeded.thesis_id, run_id)

    body = map_evidence(client, seeded.thesis_id, run_id).json()

    plan = ledger(db, run_id)["assumptions"][str(seeded.power_assumption)][
        AGENT_STRATEGY
    ]
    assert body["phase"] == "done"
    assert (plan["stop_reason"], plan["tool_errors"]) == (stop_reason, tool_errors)
    # The agent was told the limits it ran under.
    budget = AgentBudget(**params)
    opening = judge.requests[0][1][0].text
    assert f"Limits: {budget.max_turns} turns, {budget.max_tool_calls} tool" in opening
    assert plan["candidate_ids"] == []


class OtherModel(AgentJudge):
    model = "claude-sonnet-other"


def test_an_agent_step_on_another_model_closes_the_run(
    client: TestClient, db: Session, judge: AgentJudge, searches: list[Any]
) -> None:
    seeded = seeded_for_agents(db, judge, "power")
    register_agent_prompt(db)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    assert map_evidence(client, seeded.thesis_id, run_id).json()["phase"] == "agent"
    other = OtherModel()
    app.dependency_overrides[get_llm_provider] = lambda: other

    refused = map_evidence(client, seeded.thesis_id, run_id)

    assert refused.status_code == 409
    assert other.requests == []
    db.expire_all()
    assert db.get(PipelineRun, run_id).status == "failed"


def test_a_run_with_nothing_to_look_into_closes_after_round_one(
    client: TestClient, db: Session, judge: AgentJudge
) -> None:
    # Both assumptions end round one supported at medium importance.
    seeded = seeded_for_agents(db, judge)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]

    body = map_evidence(client, seeded.thesis_id, run_id).json()

    assert body["phase"] == "done"
    assert ledger(db, run_id)["agent"]["queue"] == []
    assert judge.requests == []
