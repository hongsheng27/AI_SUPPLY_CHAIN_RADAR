"""Round two's planning (10.29): the trigger table, which assumptions get an
agent after round one, and what the agent is told.

Everything runs on an in-memory database. No model is called here; the route
tests in test_evidence_mapping_agent.py run whole agent phases on the mock.
"""

import copy
from collections.abc import Generator
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.ai.prompts.thesis_agent import THESIS_AGENT_PROMPT_TEMPLATE
from backend.app.core.config import Settings
from backend.app.core.database import Base
from backend.app.models import (
    DocumentChunk,
    InvestmentThesis,
    PipelineRun,
    PromptVersion,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.services.theses.agent_runtime import AgentBudget, AgentOutcome
from backend.app.services.theses.agent_stage import (
    AGENT_STRATEGY,
    AgentSettings,
    Assignment,
    agent_assignment,
    agent_plan,
    budget_from,
    build_task,
    directional_evidence,
    enable_agent_phase,
    first_round_diagnostics,
    look_key,
    plan_agents,
)
from backend.app.services.theses.agent_tools import CheckedSubmission, DroppedId
from backend.app.services.theses.evidence_mapping_service import RUN_TYPE
from backend.app.services.theses.run_ledger import (
    LookKey,
    QueuedAgent,
    read_ledger,
    write_ledger,
)
from backend.tests.ledger_builders import make_ledger, make_plan
from backend.tests.test_candidate_generation import (
    add_document,
    add_node,
    add_run,
    add_signal,
)
from backend.tests.test_evidence_mapping_open import TABLES as MAPPING_TABLES

TABLES = [*MAPPING_TABLES, DocumentChunk.__table__]

MISSING = "missing_evidence"
SUPPORTED = "supported_by_current_evidence"
CHALLENGED = "challenged_by_current_evidence"
MIXED = "mixed_evidence"
INCONCLUSIVE = "inconclusive_evidence"


@pytest.fixture
def db() -> Generator[Session, None, None]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=TABLES)

    with Session(engine) as session:
        yield session

    engine.dispose()


# --- the trigger table ------------------------------------------------------------


@pytest.mark.parametrize(
    ("state", "importance", "support", "weaken", "expected"),
    [
        (MISSING, "high", 0, 0, Assignment("fill_gap", "either")),
        (MISSING, "medium", 0, 0, Assignment("fill_gap", "either")),
        (INCONCLUSIVE, "high", 0, 0, Assignment("fill_gap", "either")),
        (INCONCLUSIVE, "medium", 0, 0, Assignment("fill_gap", "either")),
        (SUPPORTED, "high", 4, 0, Assignment("seek_counter", "weaken")),
        (CHALLENGED, "high", 0, 4, Assignment("seek_counter", "support")),
        # Mixed with a minority of at most k = 2: look for the minority side.
        (MIXED, "high", 9, 1, Assignment("seek_counter", "weaken")),
        (MIXED, "high", 9, 2, Assignment("seek_counter", "weaken")),
        (MIXED, "high", 2, 9, Assignment("seek_counter", "support")),
        # One past k, or sides that are equal: the person reads the detail.
        (MIXED, "high", 9, 3, None),
        (MIXED, "high", 2, 2, None),
        # seek_counter is for high importance only.
        (SUPPORTED, "medium", 4, 0, None),
        (CHALLENGED, "medium", 0, 4, None),
        (MIXED, "medium", 9, 1, None),
        # Low and unknown importance start nothing, whatever the state.
        (MISSING, "low", 0, 0, None),
        (SUPPORTED, "low", 4, 0, None),
        (MISSING, "unknown", 0, 0, None),
    ],
)
def test_the_trigger_table_of_section_2_8(
    state: str, importance: str, support: int, weaken: int, expected: Any
) -> None:
    assignment = agent_assignment(
        state=state,
        importance=importance,
        support=support,
        weaken=weaken,
        mixed_k=2,
    )

    assert assignment == expected


def test_k_zero_never_looks_into_a_mixed_assumption() -> None:
    assert (
        agent_assignment(state=MIXED, importance="high", support=9, weaken=1, mixed_k=0)
        is None
    )


# --- settings ---------------------------------------------------------------------


def test_settings_go_into_the_ledger_as_whole_numbers_and_come_back() -> None:
    settings = AgentSettings(mixed_k=3, budget=AgentBudget(max_turns=5))

    params = settings.params()

    assert params == {
        "max_turns": 5,
        "max_tool_calls": 16,
        "max_input_tokens": 80_000,
        "wall_clock_seconds": 120,
        "max_tool_errors": 3,
        "max_nominations": 15,
        "mixed_k": 3,
    }
    assert all(type(value) is int for value in params.values())
    assert budget_from(params) == AgentBudget(max_turns=5)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [({"modes": ("fill_gap", "guess")}, "modes"), ({"mixed_k": -1}, "negative")],
)
def test_settings_refuse_an_unknown_mode_or_a_negative_k(
    kwargs: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        AgentSettings(**kwargs)


@pytest.mark.parametrize(
    ("value", "expected"), [(None, False), ("off", False), ("on", True)]
)
def test_the_agent_switch_is_off_unless_set_on(
    monkeypatch: pytest.MonkeyPatch, value: str | None, expected: bool
) -> None:
    if value is None:
        monkeypatch.delenv("THESIS_AGENT", raising=False)
    else:
        monkeypatch.setenv("THESIS_AGENT", value)

    assert Settings().thesis_agent is expected


def test_the_agent_switch_refuses_anything_but_on_or_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("THESIS_AGENT", "true")

    with pytest.raises(ValueError, match="true"):
        Settings()


# --- planning after round one -----------------------------------------------------


class World:
    """Twelve current signals on one node, one replaced signal, and a thesis
    whose assumptions are added per test."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.node = add_node(db, "HBM")
        document = add_document(db)
        current = add_run(db, document_id=document)
        self.signals = [
            add_signal(db, run_id=current, node_id=self.node, summary=f"signal {n}")
            for n in range(12)
        ]
        replaced_document = add_document(db)
        old = add_run(db, document_id=replaced_document)
        add_run(db, document_id=replaced_document)
        self.replaced = add_signal(db, run_id=old, node_id=self.node, summary="old")
        thesis = InvestmentThesis(title="HBM stays tight", status="confirmed")
        db.add(thesis)
        db.flush()
        self.thesis = thesis

    def assume(
        self,
        importance: str = "high",
        *,
        support: int = 0,
        weaken: int = 0,
        neutral: int = 0,
        node: bool = True,
    ) -> int:
        assumption = ThesisAssumption(
            thesis_id=self.thesis.id,
            description=f"An assumption of {importance} importance.",
            importance=importance,
            related_node_id=self.node if node else None,
        )
        self.db.add(assumption)
        self.db.flush()
        impacts = ["support"] * support + ["weaken"] * weaken + ["neutral"] * neutral
        for signal_id, impact in zip(self.signals, impacts, strict=False):
            self.judge(assumption.id, signal_id, impact)
        return assumption.id

    def judge(self, assumption_id: int, signal_id: int, impact: str) -> None:
        self.db.add(
            ThesisImpact(
                thesis_id=self.thesis.id,
                assumption_id=assumption_id,
                signal_id=signal_id,
                impact=impact,
                impact_weight="medium",
            )
        )
        self.db.flush()

    def run(
        self,
        settings: AgentSettings | None = None,
        *,
        status: str = "running",
        fingerprint: list[int] | None = None,
        model: str = "claude-sonnet-5",
    ) -> PipelineRun:
        """A run as open_mapping_run leaves it, given its agent phase."""

        run = PipelineRun(run_type=RUN_TYPE, status=status)
        write_ledger(
            run,
            make_ledger(
                thesis_id=self.thesis.id,
                model=model,
                strategies={"retrieval_v1": {"semantic_top_k": 30, "cap": 80}},
                prompt_version_ids={"thesis_impact": None},
                signal_pool={
                    "count": 12,
                    "fingerprint": fingerprint or [12, 13, 99],
                },
            ),
        )
        self.db.add(run)
        self.db.flush()
        enable_agent_phase(self.db, run, settings or AgentSettings())
        return run

    def plan(self, run: PipelineRun) -> dict[str, Any]:
        plan_agents(self.db, run, self.thesis)
        return run.run_metadata["agent"]


@pytest.fixture
def world(db: Session) -> World:
    return World(db)


def test_enabling_the_phase_records_its_settings_and_the_corpus(
    db: Session, world: World
) -> None:
    db.add(DocumentChunk(source_document_id=1, content="CoWoS", chunk_index=0))
    db.flush()

    ledger = world.run(AgentSettings(modes=("fill_gap",))).run_metadata

    assert ledger["strategies"][AGENT_STRATEGY] == AgentSettings().params()
    assert ledger["prompt_version_ids"] == {"thesis_impact": None, "thesis_agent": None}
    assert ledger["agent"] == {
        "modes": ["fill_gap"],
        "chunk_fingerprint": [1, 1, 5],
        "round_one_states": None,
        "queue": None,
        "skipped": {},
    }


def test_planning_queues_what_the_table_triggers_and_says_why_not_for_the_rest(
    world: World,
) -> None:
    missing = world.assume("high")
    inconclusive = world.assume("medium", neutral=2)
    supported_medium = world.assume("medium", support=2)
    low = world.assume("low")
    mixed = world.assume("high", support=3, weaken=1)
    challenged = world.assume("high", weaken=2)
    even = world.assume("high", support=3, weaken=3)
    minority_support = world.assume("high", support=1, weaken=3)

    agent = world.plan(world.run())

    assert agent["queue"] == [
        {"assumption_id": missing, "mode": "fill_gap", "look_for": "either"},
        {"assumption_id": inconclusive, "mode": "fill_gap", "look_for": "either"},
        {"assumption_id": mixed, "mode": "seek_counter", "look_for": "weaken"},
        {"assumption_id": challenged, "mode": "seek_counter", "look_for": "support"},
        {
            "assumption_id": minority_support,
            "mode": "seek_counter",
            "look_for": "support",
        },
    ]
    assert agent["skipped"] == {
        str(supported_medium): "no_trigger",
        str(low): "low_importance",
        str(even): "no_trigger",
    }
    assert agent["round_one_states"] == {
        str(missing): MISSING,
        str(inconclusive): INCONCLUSIVE,
        str(supported_medium): SUPPORTED,
        str(low): MISSING,
        str(mixed): MIXED,
        str(challenged): CHALLENGED,
        str(even): MIXED,
        str(minority_support): MIXED,
    }


def test_planning_counts_only_the_current_generation(world: World) -> None:
    # One support on a current signal, and a weaken on a replaced one: the
    # assumption is supported, not mixed, so the agent looks for weaken.
    assumption = world.assume("high", support=1)
    world.judge(assumption, world.replaced, "weaken")

    agent = world.plan(world.run())

    assert agent["queue"] == [
        {"assumption_id": assumption, "mode": "seek_counter", "look_for": "weaken"}
    ]


def test_a_mode_that_is_not_enabled_is_skipped(world: World) -> None:
    missing = world.assume("high")
    supported = world.assume("high", support=1)

    agent = world.plan(world.run(AgentSettings(modes=("fill_gap",))))

    assert [entry["assumption_id"] for entry in agent["queue"]] == [missing]
    assert agent["skipped"] == {str(supported): "mode_off"}


def closed_agent_run(
    world: World,
    assumption_id: int,
    *,
    stop_reason: str = "submitted",
    status: str = "success",
    prompt_version_id: int | None = None,
    mode: str = "fill_gap",
    look_for: str = "either",
    description: str | None = None,
    **run_kwargs: Any,
) -> PipelineRun:
    """An earlier run whose agent looked into the assumption, recorded as
    run_next_agent records it. The defaults are what a run now would do for
    a high-importance assumption with no evidence; each argument changes one
    part of what that earlier agent ran under."""

    run = world.run(status=status, **run_kwargs)
    ledger = read_ledger(run)
    assumption = world.db.get(ThesisAssumption, assumption_id)
    looked_with = look_key(
        ledger,
        prompt_version_id=prompt_version_id,
        mode=mode,
        look_for=look_for,
        description=description or assumption.description,
    )
    plan = agent_plan(
        QueuedAgent(assumption_id=assumption_id, mode=mode, look_for=look_for),
        AgentOutcome(
            stop_reason=stop_reason, turns=1, tool_calls=0, tool_errors=0, usage={}
        ),
        looked_with,
    )
    ledger.assumptions[assumption_id] = {AGENT_STRATEGY: plan}
    write_ledger(run, ledger)
    world.db.flush()
    return run


def test_an_assumption_an_agent_looked_into_the_same_way_is_not_run_again(
    world: World,
) -> None:
    assumption = world.assume("high")
    closed_agent_run(world, assumption)

    agent = world.plan(world.run())

    assert agent["queue"] == []
    assert agent["skipped"] == {str(assumption): "already_looked"}


@pytest.mark.parametrize(
    "earlier",
    [
        # The last look does not count.
        {"stop_reason": "provider_error"},
        {"stop_reason": "budget_exhausted"},
        {"stop_reason": "no_submit"},
        {"stop_reason": "tool_errors"},
        {"status": "failed"},
        # The agent would now run under something else.
        {"fingerprint": [11, 12, 90]},
        {"prompt_version_id": 7},
        {"model": "claude-sonnet-other"},
        {"settings": AgentSettings(budget=AgentBudget(max_turns=5))},
        {"mode": "seek_counter"},
        {"look_for": "weaken"},
        {"description": "An earlier wording of the assumption."},
    ],
)
def test_an_assumption_runs_again_unless_its_last_look_was_the_same(
    world: World, earlier: dict[str, Any]
) -> None:
    assumption = world.assume("high")
    closed_agent_run(world, assumption, **earlier)

    agent = world.plan(world.run())

    assert [entry["assumption_id"] for entry in agent["queue"]] == [assumption]


def test_the_newest_earlier_look_is_the_one_that_counts(world: World) -> None:
    assumption = world.assume("high")
    closed_agent_run(world, assumption, fingerprint=[11, 12, 90])
    closed_agent_run(world, assumption)
    # Newer still, but it handed nothing in, so it is not a look.
    closed_agent_run(world, assumption, prompt_version_id=7, stop_reason="no_submit")

    agent = world.plan(world.run())

    assert agent["skipped"] == {str(assumption): "already_looked"}


def test_planning_uses_the_prompt_registered_after_the_run_opened(
    db: Session, world: World
) -> None:
    assumption = world.assume("high")
    version = PromptVersion(
        name="thesis_agent",
        version="v",
        task_type="thesis_agent",
        prompt_text=THESIS_AGENT_PROMPT_TEMPLATE,
    )
    db.add(version)
    db.flush()
    closed_agent_run(world, assumption, prompt_version_id=version.id)
    run = world.run()
    # As a run opened before the prompt was registered records it.
    ledger = copy.deepcopy(run.run_metadata)
    ledger["prompt_version_ids"]["thesis_agent"] = None
    run.run_metadata = ledger

    assert world.plan(run)["skipped"] == {str(assumption): "already_looked"}


def test_new_chunks_alone_are_enough_to_run_again(db: Session, world: World) -> None:
    assumption = world.assume("high")
    closed_agent_run(world, assumption)
    db.add(DocumentChunk(source_document_id=1, content="new", chunk_index=0))
    db.flush()

    agent = world.plan(world.run())

    assert [entry["assumption_id"] for entry in agent["queue"]] == [assumption]


# --- what the agent is told ---------------------------------------------------------


def test_the_side_to_counter_comes_first_and_ten_are_shown(world: World) -> None:
    assumption = world.assume("high", support=8, weaken=4, neutral=0)
    world.judge(assumption, world.replaced, "support")  # replaced: not counted

    count, lines = directional_evidence(world.db, world.thesis.id, assumption, "weaken")
    shown = lines.splitlines()

    assert count == "10 of 12"
    assert shown[0] == f"- support, signal {world.signals[0]}: signal 0"
    assert [line.split(",")[0] for line in shown] == ["- support"] * 8 + [
        "- weaken"
    ] * 2

    count, lines = directional_evidence(
        world.db, world.thesis.id, assumption, "support"
    )
    assert lines.splitlines()[0] == f"- weaken, signal {world.signals[8]}: signal 8"


def test_an_assumption_without_directional_evidence_says_none(world: World) -> None:
    assumption = world.assume("high", neutral=2)

    assert directional_evidence(world.db, world.thesis.id, assumption, "either") == (
        "0 of 0",
        "(none)",
    )


def test_the_diagnostics_give_each_first_round_strategy_and_its_cap() -> None:
    plans = {
        "retrieval_v1": make_plan(
            channel_counts={"node": 3, "semantic": 2},
            candidate_ids=[1, 2, 3],
            dropped=[4],
        ),
        AGENT_STRATEGY: make_plan(channel_counts={"agent": 1}, candidate_ids=[5]),
    }

    assert first_round_diagnostics(plans) == (
        "retrieval_v1: channels node 3, semantic 2; 3 candidates kept, 1 cut by the cap"
    )
    assert first_round_diagnostics({}) == "no first-round search"


def test_the_task_carries_the_assumption_mode_and_first_round(world: World) -> None:
    with_node = world.assume("high", support=1)
    without_node = world.assume("medium", node=False)
    plans = {
        "retrieval_v1": make_plan(channel_counts={"node": 1}, candidate_ids=[1])
    }

    task = build_task(
        world.db,
        thesis_id=world.thesis.id,
        assumption=world.db.get(ThesisAssumption, with_node),
        entry=QueuedAgent(
            assumption_id=with_node, mode="seek_counter", look_for="weaken"
        ),
        plans=plans,
        prompt_version_id=8,
        budget=AgentBudget(max_turns=5, max_tool_calls=9),
    )
    other = build_task(
        world.db,
        thesis_id=world.thesis.id,
        assumption=world.db.get(ThesisAssumption, without_node),
        entry=QueuedAgent(
            assumption_id=without_node, mode="fill_gap", look_for="either"
        ),
        plans={},
        prompt_version_id=8,
        budget=AgentBudget(),
    )

    assert (task.assumption_id, task.mode, task.prompt_version_id) == (
        with_node,
        "seek_counter",
        8,
    )
    assert (
        "Related node: HBM\nMode: seek_counter\nLook for: weaken\n"
        "Limits: 5 turns, 9 tool calls"
    ) in task.opening
    assert f"- support, signal {world.signals[0]}: signal 0" in task.opening
    assert task.opening.endswith(
        "retrieval_v1: channels node 1; 1 candidates kept, 0 cut by the cap"
    )
    assert "Related node: none" in other.opening
    assert other.opening.endswith("How the first round searched: no first-round search")


# --- what the ledger keeps --------------------------------------------------------


USAGE = {
    "input_tokens": 10,
    "output_tokens": 2,
    "cache_creation_input_tokens": 0,
    "cache_read_input_tokens": 5,
}


LOOKED = {
    "signal_pool": [12, 13, 99],
    "chunks": [1, 1, 5],
    "prompt_version_id": 8,
    "model": "claude-sonnet-5",
    "budget": AgentSettings().params(),
    "mode": "fill_gap",
    "look_for": "either",
    "assumption": "0123456789abcdef",
}


def recorded_plan(mode: str, look_for: str, outcome: AgentOutcome) -> dict[str, Any]:
    """The JSON an agent's plan becomes in the ledger."""

    entry = QueuedAgent(assumption_id=1, mode=mode, look_for=look_for)
    plan = agent_plan(entry, outcome, LookKey(**LOOKED))
    return plan.model_dump(mode="json", exclude_unset=True)


def test_a_submitted_agent_becomes_a_plan_of_its_accepted_ids() -> None:
    submission = CheckedSubmission(
        outcome="nominated",
        nominated_ids=(7, 9),
        accepted_ids=(7,),
        dropped=(DroppedId(9, "not_seen"),),
        whys={7: "lead times stretch", 9: "x"},
        passages_without_signal=(101,),
        searched="HBM lead times",
    )
    outcome = AgentOutcome(
        stop_reason="submitted",
        turns=3,
        tool_calls=2,
        tool_errors=0,
        usage=USAGE,
        submission=submission,
    )

    plan = recorded_plan("fill_gap", "either", outcome)

    assert plan == {
        "channel_counts": {"agent": 1},
        "candidate_ids": [7],
        "dropped": [],
        "judged": 0,
        "skipped_existing": 0,
        "failed": 0,
        "mode": "fill_gap",
        "look_for": "either",
        "stop_reason": "submitted",
        "exhausted": None,
        "error": None,
        "turns": 3,
        "tool_calls": 2,
        "tool_errors": 0,
        "usage": USAGE,
        "outcome": "nominated",
        "nominated_ids": [7, 9],
        "rejected": [{"signal_id": 9, "reason": "not_seen"}],
        "whys": {"7": "lead times stretch", "9": "x"},
        "passages_without_signal": [101],
        "searched": "HBM lead times",
        "looked_with": LOOKED,
    }


def test_an_agent_that_did_not_submit_leaves_an_empty_plan_and_its_reason() -> None:
    outcome = AgentOutcome(
        stop_reason="budget_exhausted",
        turns=8,
        tool_calls=16,
        tool_errors=1,
        usage=USAGE,
        exhausted="max_turns",
    )

    plan = recorded_plan("seek_counter", "support", outcome)

    assert plan["candidate_ids"] == []
    assert plan["channel_counts"] == {"agent": 0}
    assert (plan["stop_reason"], plan["exhausted"]) == ("budget_exhausted", "max_turns")
    assert (plan["outcome"], plan["nominated_ids"], plan["rejected"]) == (None, [], [])
