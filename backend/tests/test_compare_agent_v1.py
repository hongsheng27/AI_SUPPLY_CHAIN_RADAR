"""The offline comparison of the agent against the oracle (10.30).

A small world stands in for ai_radar_en: three assumptions over fourteen
signals, an oracle file that labels every pair, and a retrieval_v1 file that
names round one's candidates. The agent is the mock on a turn script that
searches, lists signals and submits; the passage search is a fake. Nothing is
billed and nothing is written to the database; files go to a temporary folder.

Round one, as the files leave it:

    A (high, node HBM): candidates s0-s11, 9 support, 2 weaken (s3, s7),
                        1 neutral (s5) -> mixed, minority 2 <= k -> look for weaken.
                        Left out: s12 weaken, s13 support.
    B (high):           candidates s0-s3, all support -> supported -> weaken.
                        Left out: s4 weaken; s5-s13 neutral.
    C (low):            candidate s0 -> no agent, low importance.

The script nominates s12, s13 and s0. s0 is a candidate everywhere, so the
tools drop it as already judged.
"""

import dataclasses
import hashlib
import json
from collections.abc import Generator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.prompts.thesis_agent import THESIS_AGENT_PROMPT_TEMPLATE
from backend.app.ai.providers import factory
from backend.app.ai.providers.mock_provider import MockProvider, scripted_turn
from backend.app.ai.providers.turns import AssistantTurn
from backend.app.core import database
from backend.app.core.database import Base
from backend.app.models import (
    DocumentChunk,
    InvestmentThesis,
    PipelineRun,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.rag import embeddings
from backend.app.rag.retrieval import RetrievedChunk
from backend.app.services.common.run_trace import RunTrace
from backend.app.services.theses import agent_tools
from backend.app.services.theses.agent_runtime import AgentBudget, AgentOutcome
from backend.app.services.theses.agent_stage import (
    AgentSettings,
    Assignment,
    build_task,
)
from backend.app.services.theses.agent_tools import CheckedSubmission
from backend.app.services.theses.candidate_generation import load_signal_pool
from backend.app.services.theses.run_ledger import QueuedAgent
from backend.scripts import compare_agent_v1 as compare
from backend.tests.ledger_builders import make_plan
from backend.tests.test_candidate_generation import (
    add_document,
    add_node,
    add_run,
    add_signal,
)
from backend.tests.test_evidence_mapping_judging import register_judge_prompt
from backend.tests.test_evidence_mapping_open import TABLES as MAPPING_TABLES

TABLES = [*MAPPING_TABLES, DocumentChunk.__table__]
FLASH = "deepseek-ai/DeepSeek-V4.1-Flash-1017"
WHY = "why-kept-in-the-file-only"
SEARCHED = "searched-kept-in-the-file-only"
LONG_SUMMARY = "HBM   orders\n" + "stretch " * 40
USAGE = {
    "input_tokens": 1000,
    "output_tokens": 500,
    "cache_creation_input_tokens": 0,
    "cache_read_input_tokens": 2000,
}
# Flash at list price: (1000 * 0.20 + 2000 * 0.006 + 500 * 0.60) / 1e6.
COST_PER_TURN = 0.000512
CHANNELS = {"company": 0, "node": 12, "node_1hop": 2, "semantic": 5}


class Agent(MockProvider):
    """The mock, named and budgeted like the registered model, counting turns."""

    model = FLASH
    thinking_budget = 2048

    def __init__(self, turn_script: list[AssistantTurn]) -> None:
        super().__init__(turn_script)
        self.turns = 0

    def complete_turn(self, **kwargs: Any) -> AssistantTurn:
        self.turns += 1
        return super().complete_turn(**kwargs)


def billed(turn: AssistantTurn) -> AssistantTurn:
    return dataclasses.replace(turn, usage=dict(USAGE))


@dataclass
class World:
    db: Session
    thesis_id: int
    a: int
    b: int
    c: int
    signals: list[int]

    def labels(self) -> dict[tuple[int, int], str]:
        s = self.signals
        labels: dict[tuple[int, int], str] = {}
        for index, signal_id in enumerate(s):
            labels[(self.a, signal_id)] = (
                "weaken"
                if index in (3, 7, 12)
                else "neutral"
                if index == 5
                else "support"
            )
            labels[(self.b, signal_id)] = (
                "support" if index < 4 else "weaken" if index == 4 else "neutral"
            )
            labels[(self.c, signal_id)] = "support" if index == 0 else "unclear"
        return labels

    def candidates(self) -> dict[int, list[int]]:
        s = self.signals
        return {self.a: s[:12], self.b: s[:4], self.c: s[:1]}

    def settings(self) -> dict[str, Any]:
        return {
            "database": ":memory:",
            "thesis_id": self.thesis_id,
            "assumption_ids": [self.a, self.b, self.c],
            "model": FLASH,
            "thinking_budget": 2048,
            "prompt_version_id": 1,
            "signal_pool_fingerprint": list(load_signal_pool(self.db).fingerprint),
        }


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


@pytest.fixture
def world(db: Session) -> World:
    assert register_judge_prompt(db) == 1
    hbm = add_node(db, "HBM")
    run = add_run(db, document_id=add_document(db))
    signals = [
        add_signal(
            db,
            run_id=run,
            node_id=hbm if index < 12 else None,
            summary=LONG_SUMMARY if index == 1 else f"signal {index}",
        )
        for index in range(14)
    ]
    thesis = InvestmentThesis(title="AI capex", status="confirmed")
    db.add(thesis)
    db.flush()
    a = ThesisAssumption(
        thesis_id=thesis.id,
        description="HBM supply stays short.",
        importance="high",
        related_node_id=hbm,
    )
    b = ThesisAssumption(
        thesis_id=thesis.id, description="Power limits.", importance="high"
    )
    c = ThesisAssumption(thesis_id=thesis.id, description="Minor.", importance="low")
    db.add_all([a, b, c])
    db.commit()
    return World(db, thesis.id, a.id, b.id, c.id, signals)


def write_oracle(
    path: Path,
    world: World,
    *,
    labels: dict[tuple[int, int], str] | None = None,
    settings: dict[str, Any] | None = None,
) -> Path:
    labels = world.labels() if labels is None else labels
    lines = [
        {
            "kind": "header",
            "settings": settings or world.settings(),
            "pairs": len(labels),
        },
        *(
            {
                "kind": "judgment",
                "assumption_id": assumption_id,
                "signal_id": signal_id,
                "impact": impact,
            }
            for (assumption_id, signal_id), impact in labels.items()
        ),
    ]
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


def write_retrieval(
    path: Path,
    world: World,
    oracle: Path,
    *,
    settings: dict[str, Any] | None = None,
    strategy: str = "retrieval_v1",
) -> Path:
    record = {
        "oracle": f"outputs/eval/{oracle.name}",
        "settings": settings or world.settings(),
        "strategy": strategy,
        "assumptions": {
            str(assumption_id): {
                "candidate_ids": ids,
                "dropped": [world.signals[12]] if assumption_id == world.a else [],
                "channels": {
                    channel: {"found": count, "found_in_d": 0}
                    for channel, count in CHANNELS.items()
                },
            }
            for assumption_id, ids in world.candidates().items()
        },
    }
    path.write_text(json.dumps(record))
    return path


@pytest.fixture
def files(world: World, tmp_path: Path) -> tuple[Path, Path]:
    oracle = write_oracle(tmp_path / "oracle-x.jsonl", world)
    return oracle, write_retrieval(tmp_path / "retrieval.json", world, oracle)


def script(world: World) -> list[AssistantTurn]:
    s = world.signals
    return [
        billed(scripted_turn("t1", "search_passages", {"query": "HBM supply"})),
        billed(scripted_turn("t2", "find_signals", {"signal_type": "demand_increase"})),
        billed(
            scripted_turn(
                "t3",
                "submit_candidates",
                {
                    "nominations": [
                        {"signal_id": s[12], "why": WHY},
                        {"signal_id": s[13], "why": WHY},
                        {"signal_id": s[0], "why": WHY},
                    ],
                    "passages_without_signal": [101],
                    "searched": SEARCHED,
                    "outcome": "nominated",
                },
            )
        ),
    ]


class Search:
    """Stands in for the hybrid search, which needs pgvector."""

    def __init__(self) -> None:
        self.queries: list[str] = []

    def __call__(self, query: str, top_k: int) -> list[RetrievedChunk]:
        self.queries.append(query)
        return [
            RetrievedChunk(
                chunk_id=101,
                source_document_id=1,
                source_title="t",
                source_url=None,
                published_at=None,
                chunk_index=0,
                content="HBM supply passage.",
                score=0.5,
            )
        ]


def comparison(
    world: World,
    files: tuple[Path, Path],
    provider: Agent,
    *,
    only: tuple[int, ...] | None = None,
    settings: AgentSettings | None = None,
) -> compare.Comparison:
    oracle = compare.read_oracle(files[0])
    return compare.Comparison(
        db=world.db,
        provider=provider,
        oracle=oracle,
        plans=compare.read_round_one(files[1], files[0], oracle),
        settings=settings or AgentSettings(),
        assumption_ids=only or (world.a, world.b, world.c),
    )


def lines_of(path: Path, records: list[Any], tail: str = "") -> Path:
    path.write_text("".join(json.dumps(record) + "\n" for record in records) + tail)
    return path


def judgment(signal_id: int, impact: str) -> dict[str, Any]:
    return {
        "kind": "judgment",
        "assumption_id": 1,
        "signal_id": signal_id,
        "impact": impact,
    }


def failure(signal_id: int) -> dict[str, Any]:
    return {"kind": "failure", "assumption_id": 1, "signal_id": signal_id, "error": "e"}


HEADER = {"kind": "header", "settings": {}, "pairs": 2}


# --- the files --------------------------------------------------------------------


def test_the_oracle_keeps_each_pairs_last_judgment(tmp_path: Path) -> None:
    path = lines_of(
        tmp_path / "o.jsonl",
        [
            HEADER,
            judgment(10, "neutral"),
            failure(11),
            judgment(11, "support"),
            judgment(10, "weaken"),
            failure(10),  # after a judgment: the judgment stands
        ],
        tail='{"kind": "judgm',  # a write that did not finish
    )

    oracle = compare.read_oracle(path)

    assert oracle.labels == {(1, 10): "weaken", (1, 11): "support"}
    assert oracle.settings == {}


@pytest.mark.parametrize(
    ("records", "tail", "message"),
    [
        ([judgment(10, "support"), HEADER], "", "does not start with a header"),
        ([HEADER, judgment(10, "support"), failure(11)], "", "1 only failed"),
        (
            [HEADER | {"pairs": 1}, judgment(10, "support"), failure(11)],
            "",
            "holds 1 of 1 judgments \\(1 only failed\\)",
        ),
        ([HEADER, judgment(10, "support")], "", "holds 1 of 2"),
        (
            [HEADER, judgment(10, "support"), judgment(11, "x") | {"kind": "other"}],
            "",
            "has kind 'other'",
        ),
        ([], '{"kind": "header"', "is empty"),
    ],
)
def test_an_oracle_with_holes_or_a_bad_line_is_refused(
    tmp_path: Path, records: list[Any], tail: str, message: str
) -> None:
    path = lines_of(tmp_path / "o.jsonl", records, tail)

    with pytest.raises(compare.CompareRefusedError, match=message):
        compare.read_oracle(path)


def test_an_oracle_line_that_is_not_json_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "o.jsonl"
    path.write_text(json.dumps(HEADER) + "\nnot json\n")

    with pytest.raises(compare.CompareRefusedError, match="line 2 is not JSON"):
        compare.read_oracle(path)
    with pytest.raises(compare.CompareRefusedError, match="No oracle"):
        compare.read_oracle(tmp_path / "missing.jsonl")


def test_round_one_is_read_with_the_products_channel_counts(
    world: World, files: tuple[Path, Path]
) -> None:
    oracle = compare.read_oracle(files[0])

    plans = compare.read_round_one(files[1], files[0], oracle)

    plan = plans[world.a]
    assert plan.candidate_ids == tuple(world.signals[:12])
    assert plan.dropped == (world.signals[12],)
    assert list(plan.channel_counts.items()) == list(CHANNELS.items())
    assert plans[world.c].candidate_ids == (world.signals[0],)


def test_round_one_from_another_oracle_or_strategy_is_refused(
    world: World, files: tuple[Path, Path], tmp_path: Path
) -> None:
    oracle_path, _ = files
    oracle = compare.read_oracle(oracle_path)
    other_settings = world.settings() | {"thinking_budget": 0}
    cases = [
        (write_retrieval(tmp_path / "1.json", world, oracle_path, strategy="x"), "'x'"),
        (
            write_retrieval(tmp_path / "2.json", world, tmp_path / "other.jsonl"),
            "not oracle-x.jsonl",
        ),
        (
            write_retrieval(
                tmp_path / "3.json", world, oracle_path, settings=other_settings
            ),
            "other settings",
        ),
        (tmp_path / "missing.json", "No retrieval_v1"),
    ]

    for path, message in cases:
        with pytest.raises(compare.CompareRefusedError, match=message):
            compare.read_round_one(path, oracle_path, oracle)


# --- the live settings ------------------------------------------------------------


def test_matching_settings_pass_the_check(
    world: World, files: tuple[Path, Path]
) -> None:
    live = comparison(world, files, Agent(script(world))).check()

    assert live == world.settings()


def test_a_provider_with_another_reasoning_budget_is_refused(
    world: World, files: tuple[Path, Path]
) -> None:
    provider = Agent(script(world))
    provider.thinking_budget = 1024

    with pytest.raises(compare.CompareRefusedError, match="thinking_budget: 2048"):
        comparison(world, files, provider).check()


@pytest.mark.parametrize(
    ("key", "recorded"),
    [
        ("database", "ai_radar_en"),
        ("thesis_id", 99),
        ("model", "claude-sonnet-5"),
        ("thinking_budget", 0),
        ("prompt_version_id", 7),
        ("signal_pool_fingerprint", [1052, 1385, 192605]),
    ],
)
def test_each_setting_that_differs_is_named(
    world: World, tmp_path: Path, key: str, recorded: Any
) -> None:
    settings = world.settings() | {key: recorded}
    oracle = write_oracle(tmp_path / "o.jsonl", world, settings=settings)
    files = (
        oracle,
        write_retrieval(tmp_path / "r.json", world, oracle, settings=settings),
    )

    with pytest.raises(compare.CompareRefusedError, match=f"{key}: ") as refused:
        comparison(world, files, Agent(script(world))).check()

    assert str(refused.value).count(" now") == (2 if key == "thesis_id" else 1)


def test_an_assumption_moved_to_another_thesis_is_a_difference(
    world: World, files: tuple[Path, Path]
) -> None:
    other = InvestmentThesis(title="other", status="confirmed")
    world.db.add(other)
    world.db.flush()
    world.db.get(ThesisAssumption, world.c).thesis_id = other.id
    world.db.commit()

    with pytest.raises(compare.CompareRefusedError, match="assumption_ids"):
        comparison(world, files, Agent(script(world))).check()


def test_a_pooled_signal_the_oracle_never_labelled_is_refused(
    world: World, tmp_path: Path
) -> None:
    labels = world.labels()
    del labels[(world.b, world.signals[13])]
    oracle = write_oracle(tmp_path / "o.jsonl", world, labels=labels)
    files = (oracle, write_retrieval(tmp_path / "r.json", world, oracle))

    with pytest.raises(
        compare.CompareRefusedError,
        match=f"no label for 1 pooled signals of assumption {world.b}",
    ):
        comparison(world, files, Agent(script(world))).check()


def test_an_assumption_without_round_one_is_refused(
    world: World, files: tuple[Path, Path]
) -> None:
    compared = comparison(world, files, Agent(script(world)))
    del compared.plans[world.b]

    with pytest.raises(compare.CompareRefusedError, match=rf"\[{world.b}\]"):
        compared.check()


# --- round one, and what the agent is told ----------------------------------------


def test_round_one_falls_in_the_trigger_tables_rows(
    world: World, files: tuple[Path, Path]
) -> None:
    rounds = comparison(world, files, Agent(script(world))).first_rounds()

    assert compare.trigger_row(rounds[world.a]) == (
        "mixed_evidence",
        "seek_counter",
        "weaken",
    )
    assert (rounds[world.a].support, rounds[world.a].weaken) == (9, 2)
    assert compare.trigger_row(rounds[world.b]) == (
        "supported_by_current_evidence",
        "seek_counter",
        "weaken",
    )
    assert compare.trigger_row(rounds[world.c]) == (
        "supported_by_current_evidence",
        None,
        None,
    )


@pytest.mark.parametrize(
    "assignment",
    [
        Assignment("seek_counter", "weaken"),
        Assignment("seek_counter", "support"),
        Assignment("fill_gap", "either"),
    ],
)
def test_the_first_message_is_the_one_build_task_writes(
    world: World, files: tuple[Path, Path], assignment: Assignment
) -> None:
    """The same round one, once as ThesisImpact rows in judging order for the
    product's build_task, once as the files for this script."""

    compared = comparison(world, files, Agent(script(world)))
    plan = compared.plans[world.a]
    labels = compared.oracle.labels
    for signal_id in plan.candidate_ids:
        world.db.add(
            ThesisImpact(
                thesis_id=world.thesis_id,
                assumption_id=world.a,
                signal_id=signal_id,
                impact=labels[(world.a, signal_id)],
                impact_weight="medium",
            )
        )
    world.db.commit()
    assumption = world.db.get(ThesisAssumption, world.a)
    budget = AgentBudget(max_turns=5, max_tool_calls=9)

    product = build_task(
        world.db,
        thesis_id=world.thesis_id,
        assumption=assumption,
        entry=QueuedAgent(
            assumption_id=world.a, mode=assignment.mode, look_for=assignment.look_for
        ),
        plans={
            "retrieval_v1": make_plan(
                channel_counts=plan.channel_counts,
                candidate_ids=list(plan.candidate_ids),
                dropped=list(plan.dropped),
            )
        },
        prompt_version_id=4,
        budget=budget,
    )
    offline = compare.build_agent_task(
        world.db,
        assumption=assumption,
        assignment=assignment,
        labels=labels,
        plan=plan,
        budget=budget,
        prompt_version_id=4,
    )

    assert offline == product
    assert "10 of 11" in offline.opening
    assert "node 12, node_1hop 2" in offline.opening


# --- the agents, measured ---------------------------------------------------------


def run(
    world: World, files: tuple[Path, Path], tmp_path: Path, **kwargs: Any
) -> tuple[dict[str, Any], Agent, Search, Path]:
    provider = Agent(script(world))
    search = Search()
    trace_path = tmp_path / "trace.jsonl"
    runs = kwargs.pop("runs", 2)
    results = comparison(world, files, provider, **kwargs).run(
        runs=runs, search=search, trace=RunTrace(trace_path, trace_id="t")
    )
    return results, provider, search, trace_path


def test_each_triggered_agent_is_measured_against_the_oracle(
    world: World, files: tuple[Path, Path], tmp_path: Path
) -> None:
    s = world.signals
    results, provider, search, _ = run(world, files, tmp_path)

    a = results[str(world.a)]
    assert a["round_one"] == {
        "state": "mixed_evidence",
        "support": 9,
        "weaken": 2,
        "mode": "seek_counter",
        "look_for": "weaken",
        "candidates": 12,
        "directed_in_oracle": 13,
        "held": 11,
        "missed_directed": 2,
        "missed_weaken": 1,
        "missed_support": 1,
    }
    first = a["runs"][0]
    assert (first["stop_reason"], first["closing"]) == ("submitted", None)
    assert (first["turns"], first["tool_calls"]) == (3, 2)
    assert first["nominated_ids"] == [s[12], s[13], s[0]]
    assert first["accepted_ids"] == [s[12], s[13]]
    assert first["rejected"] == [{"signal_id": s[0], "reason": "already_judged"}]
    assert first["accepted_impacts"] == {str(s[12]): "weaken", str(s[13]): "support"}
    assert first["directed_gain_ids"] == [s[12], s[13]]
    assert (first["directed_gain"], first["sought_gain"]) == (2, 1)
    assert first["sought_gain_ids"] == [s[12]]
    assert first["precision"] == 1.0
    assert first["judge_calls_needed"] == 2
    assert first["cost_usd"] == pytest.approx(3 * COST_PER_TURN)
    # Three weaken now: past k, so the trigger table no longer sends an agent.
    assert first["state_after"] == "mixed_evidence"
    assert first["trigger_changed"] is True
    assert first["passages_without_signal"] == [101]
    assert first["whys"] == {str(s[12]): WHY, str(s[13]): WHY, str(s[0]): WHY}
    assert first["searched"] == SEARCHED
    assert a["summary"] == {
        "runs": 2,
        "stop_reasons": {"submitted": 2},
        "closing": {},
        "directed_gain_union": 2,
        "directed_gain_union_ids": sorted([s[12], s[13]]),
        "mean_directed_gain": 2.0,
        "mean_jaccard": 1.0,
        "cost_usd": pytest.approx(6 * COST_PER_TURN),
        "cost_per_directed_pair": pytest.approx(6 * COST_PER_TURN / 4),
        "judge_calls_needed": 4,
        "trigger_changed_runs": 2,
    }

    b = results[str(world.b)]["runs"][0]
    assert (b["accepted_ids"], b["directed_gain"], b["precision"]) == (
        [s[12], s[13]],
        0,
        0.0,
    )
    assert b["trigger_changed"] is False
    assert b["judge_calls_needed"] == 2
    b_first = results[str(world.b)]["round_one"]
    assert (b_first["held"], b_first["missed_weaken"], b_first["missed_support"]) == (
        4,
        1,
        0,
    )
    assert results[str(world.b)]["summary"]["cost_per_directed_pair"] is None

    assert results[str(world.c)] == {
        "round_one": results[str(world.c)]["round_one"],
        "runs": [],
        "skipped": "low_importance",
    }
    assert provider.turns == 2 * 2 * 3
    assert len(search.queries) == 4


def test_the_agent_only_reads(
    world: World, files: tuple[Path, Path], tmp_path: Path
) -> None:
    run(world, files, tmp_path)
    db = world.db

    assert not db.new and not db.dirty and not db.deleted
    assert db.scalar(select(func.count(ThesisImpact.id))) == 0
    assert db.scalar(select(func.count(PipelineRun.id))) == 0


def test_each_run_is_a_span_its_turns_point_at(
    world: World, files: tuple[Path, Path], tmp_path: Path
) -> None:
    _, _, _, trace_path = run(world, files, tmp_path, runs=1, only=(world.a,))
    events = [json.loads(line) for line in trace_path.read_text().splitlines()]

    spans = [event for event in events if event["event"] == "agent_run"]
    assert [(span["assumption_id"], span["run"]) for span in spans] == [(world.a, 1)]
    children = [event for event in events if event["event"] != "agent_run"]
    assert children
    assert {event["parent_span_id"] for event in children} == {spans[0]["span_id"]}


def test_an_agent_that_stops_without_submitting_finds_nothing(
    world: World, files: tuple[Path, Path], tmp_path: Path
) -> None:
    provider = Agent(
        [
            AssistantTurn(
                text="done", tool_calls=[], stop_reason="end_turn", usage=dict(USAGE)
            )
        ]
    )
    results = comparison(world, files, provider, only=(world.a,)).run(
        runs=1, search=Search(), trace=RunTrace(tmp_path / "t.jsonl", trace_id="t")
    )

    entry = results[str(world.a)]
    stopped = entry["runs"][0]
    assert stopped["stop_reason"] != "submitted"
    assert (stopped["accepted_ids"], stopped["directed_gain"]) == ([], 0)
    assert stopped["precision"] is None
    assert stopped["trigger_changed"] is False
    assert stopped["cost_usd"] == pytest.approx(COST_PER_TURN)
    assert entry["summary"]["mean_jaccard"] is None
    assert list(results) == [str(world.a)]
    assert "precision -" in "\n".join(compare.report_lines(results))


def test_a_mode_that_is_off_sends_no_agent(
    world: World, files: tuple[Path, Path], tmp_path: Path
) -> None:
    results, provider, _, _ = run(
        world, files, tmp_path, settings=AgentSettings(modes=("fill_gap",))
    )

    assert [results[str(key)]["skipped"] for key in (world.a, world.b)] == [
        "mode_off",
        "mode_off",
    ]
    assert provider.turns == 0


def test_a_medium_assumption_round_one_supports_gets_no_agent(
    world: World, files: tuple[Path, Path], tmp_path: Path
) -> None:
    world.db.get(ThesisAssumption, world.c).importance = "medium"
    world.db.commit()

    results, _, _, _ = run(world, files, tmp_path, runs=1, only=(world.c,))

    assert results[str(world.c)]["skipped"] == "no_trigger"


def submitted(*accepted: int, closing: str | None = None) -> AgentOutcome:
    return AgentOutcome(
        stop_reason="submitted",
        turns=2,
        tool_calls=1,
        tool_errors=0,
        usage=dict(USAGE),
        closing=closing,
        submission=CheckedSubmission(
            outcome="nominated",
            nominated_ids=accepted,
            accepted_ids=accepted,
            dropped=(),
        ),
    )


@pytest.mark.parametrize(
    ("picked", "sought", "state", "precision"),
    [
        # A neutral judgment alone moves missing to inconclusive.
        ((5,), [], "inconclusive_evidence", 0.0),
        # Sent for either side, both directed pairs are on the side sought.
        ((5, 4, 0), [4, 0], "mixed_evidence", 2 / 3),
    ],
)
def test_an_agent_sent_to_fill_a_gap_is_measured_on_either_side(
    world: World,
    picked: tuple[int, ...],
    sought: list[int],
    state: str,
    precision: float,
) -> None:
    s = world.signals
    labels = world.labels()
    assumption = world.db.get(ThesisAssumption, world.b)
    first = compare.round_one(labels, assumption, [], mixed_k=2)
    assert compare.trigger_row(first) == ("missing_evidence", "fill_gap", "either")

    measured = compare.measure(
        submitted(*(s[index] for index in picked)),
        assumption=assumption,
        labels=labels,
        first=first,
        candidate_ids=[],
        look_for="either",
        model=FLASH,
        mixed_k=2,
    )

    assert measured["sought_gain_ids"] == [s[index] for index in sought]
    assert measured["state_after"] == state
    assert measured["precision"] == pytest.approx(precision)
    assert measured["trigger_changed"] is True
    # usage is the run's total, here one turn's worth.
    assert measured["cost_usd"] == pytest.approx(COST_PER_TURN)


def test_the_summary_compares_every_pair_of_runs_and_keeps_an_unknown_cost() -> None:
    def measured(
        accepted: list[int], cost: float | None, closing: str | None = None
    ) -> dict[str, Any]:
        return {
            "stop_reason": "submitted",
            "closing": closing,
            "accepted_ids": accepted,
            "directed_gain_ids": accepted[:1],
            "directed_gain": len(accepted[:1]),
            "cost_usd": cost,
            "judge_calls_needed": len(accepted),
            "trigger_changed": False,
        }

    summary = compare.summarize(
        [
            measured([1, 2], 0.01),
            measured([2, 3], 0.01, closing="max_tool_calls"),
            measured([], None),
        ]
    )

    # 1-2: 1/3, 1-3 and 2-3: nothing in common.
    assert summary["mean_jaccard"] == pytest.approx(1 / 9)
    assert summary["directed_gain_union"] == 2
    assert summary["cost_usd"] is None
    assert summary["cost_per_directed_pair"] is None
    assert summary["closing"] == {"max_tool_calls": 1}
    assert compare.jaccard([], []) is None


def test_a_submit_in_the_closing_turn_is_recorded(
    world: World, files: tuple[Path, Path], tmp_path: Path
) -> None:
    """With three turns allowed, the script's third turn, its submit, is the
    closing turn."""

    results, _, _, _ = run(
        world,
        files,
        tmp_path,
        runs=1,
        only=(world.a,),
        settings=AgentSettings(budget=AgentBudget(max_turns=3)),
    )

    entry = results[str(world.a)]
    assert (entry["runs"][0]["stop_reason"], entry["runs"][0]["closing"]) == (
        "submitted",
        "max_turns",
    )
    assert entry["summary"]["closing"] == {"max_turns": 1}
    assert "run 1: submitted in a closing turn (max_turns), 3 turns" in "\n".join(
        compare.report_lines(results)
    )


# --- the command ------------------------------------------------------------------


@pytest.fixture
def command(
    world: World,
    engine: Engine,
    files: tuple[Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[list[str], Agent, list[str]]:
    """main's arguments, the agent it will be handed, and a list that gets a
    line whenever main builds the embeddings or the passage search."""

    provider = Agent(script(world))
    built: list[str] = []

    def embedding_provider() -> str:
        built.append("embeddings")
        return "embeddings"

    def hybrid_search(db: Session, embedder: str) -> Search:
        built.append(f"search with {embedder}")
        return Search()

    monkeypatch.setattr(factory, "build_llm_provider", lambda: provider)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
    monkeypatch.setattr(embeddings, "build_embedding_provider", embedding_provider)
    monkeypatch.setattr(agent_tools, "hybrid_search", hybrid_search)

    oracle, retrieval = files
    argv = [
        "--oracle",
        str(oracle),
        "--retrieval",
        str(retrieval),
        "--out",
        str(tmp_path / "agent.json"),
        "--trace-dir",
        str(tmp_path / "traces"),
    ]
    return argv, provider, built


def test_without_execute_nothing_is_called_or_written(
    world: World,
    command: tuple[list[str], Agent, list[str]],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    argv, provider, built = command

    compare.main(argv)

    printed = capsys.readouterr().out
    assert (
        f"assumption {world.a}: round one mixed_evidence (support 9, weaken 2) -> "
        "seek_counter, look for weaken"
    ) in printed
    assert f"assumption {world.c}: round one supported_by_current_evidence" in printed
    assert "-> no agent" in printed
    assert "No calls made" in printed
    assert provider.turns == 0
    assert built == []
    assert not (tmp_path / "agent.json").exists()
    assert not (tmp_path / "traces").exists()


def test_execute_writes_the_file_and_prints_only_ids_and_counts(
    world: World,
    command: tuple[list[str], Agent, list[str]],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    argv, provider, built = command

    compare.main([*argv, "--execute", "--runs", "1", "--only", str(world.a)])

    printed = capsys.readouterr().out
    record = json.loads((tmp_path / "agent.json").read_text())
    assert built == ["embeddings", "search with embeddings"]
    assert provider.turns == 3
    assert record["settings"] == world.settings()
    assert record["chunk_fingerprint"] == [0, 0, 0]
    assert (
        record["agent"]["template_sha256"]
        == hashlib.sha256(THESIS_AGENT_PROMPT_TEMPLATE.encode()).hexdigest()
    )
    assert record["agent"]["budget"]["mixed_k"] == 2
    assert record["runs_per_assumption"] == 1
    assert list(record["assumptions"]) == [str(world.a)]
    assert record["assumptions"][str(world.a)]["runs"][0]["searched"] == SEARCHED
    assert Path(record["trace_file"]).parent == tmp_path / "traces" / "memory"
    assert Path(record["trace_file"]).exists()
    assert "directed gain 2 (sought side 1), precision 1.00" in printed
    for text in (WHY, SEARCHED, "signal 12", "HBM supply passage"):
        assert text not in printed


def test_an_existing_out_file_stops_before_any_call(
    command: tuple[list[str], Agent, list[str]], tmp_path: Path
) -> None:
    argv, provider, built = command
    (tmp_path / "agent.json").write_text("{}")

    with pytest.raises(SystemExit):
        compare.main([*argv, "--execute"])

    assert (tmp_path / "agent.json").read_text() == "{}"
    assert provider.turns == 0
    assert built == []


@pytest.mark.parametrize(
    "extra", [["--runs", "0"], ["--runs", "11"], ["--only", "999"]]
)
def test_a_bad_argument_stops_before_any_call(
    command: tuple[list[str], Agent, list[str]], tmp_path: Path, extra: list[str]
) -> None:
    argv, provider, built = command

    with pytest.raises(SystemExit):
        compare.main([*argv, "--execute", *extra])

    assert not (tmp_path / "agent.json").exists()
    assert provider.turns == 0
    assert built == []
