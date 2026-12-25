"""The long-context baseline (10.24, week-10.md §2.10 comparison 3): every
pooled signal in one prompt per assumption, 3 runs each, measured against an
oracle snapshot.

Runs on an in-memory database with a scripted selector; the oracle, the
report and the trace go to a temporary folder.
"""

import json
from collections.abc import Callable, Generator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.ai.prompts.select_candidates import (
    SELECT_CANDIDATES_PROMPT_TEMPLATE,
    build_select_candidates_cache_prefix,
    build_signal_listing,
)
from backend.app.ai.providers.base import LLMProvider
from backend.app.core.database import Base
from backend.app.models import (
    ExtractedSignal,
    InvestmentThesis,
    PromptVersion,
    ThesisAssumption,
)
from backend.app.services.theses.candidate_generation import load_signal_pool
from backend.app.services.theses.evidence_mapping_service import stored_path
from backend.app.services.theses.thesis_service import build_assumption_context
from backend.scripts import long_context_baseline, register_prompt_version
from backend.scripts.long_context_baseline import (
    BaselineRefusedError,
    find_oracle,
    jaccard,
    plan_calls,
    run_baseline,
)
from backend.tests.test_candidate_generation import add_document, add_run, add_signal
from backend.tests.test_evidence_mapping_open import TABLES

# A model with a price in pricing.py, so the cost estimate is exercised.
MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1017"
BUDGET = 2048

SUMMARIES = (
    "HBM orders rise",
    "DRAM prices drop",
    "PCB lead times grow",
    "Power gear\tships\nlate",
    "Optics demand steady",
    "Substrate capex up",
    "Cooling backlog",
    "Memory inventory high",
)


class ScriptedSelector(LLMProvider):
    """Returns the scripted id lists in turn; keeps each prompt it is sent.

    A script entry that is an exception is raised instead, after the usage is
    set, as a call that came back and then failed would leave it.
    """

    model = MODEL
    thinking_budget = BUDGET

    def __init__(
        self,
        script: list[Any],
        *,
        before_each: Callable[[int], None] | None = None,
    ) -> None:
        self.script = list(script)
        self.before_each = before_each
        self.prompts: list[str] = []
        self.prefixes: list[str | None] = []
        self.last_usage: dict[str, int] | None = None
        self.last_stop_reason: str | None = None

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict[str, Any]:
        if self.before_each is not None:
            self.before_each(len(self.prompts))
        self.prompts.append(prompt)
        self.prefixes.append(cache_prefix)
        self.last_usage = {
            "input_tokens": 1000,
            "output_tokens": 100,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 0,
        }
        self.last_stop_reason = "tool_use"

        answer = self.script.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return {"signal_ids": answer}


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


class World:
    """The seeded database: ids to script against and the oracle's verdicts."""

    def __init__(self, db: Session, tmp_path: Path) -> None:
        document = add_document(db)
        # A signal of a run the next run of the same document replaced: not in
        # the pool, so never listed and never counted.
        old_run = add_run(db, document_id=document)
        self.replaced = add_signal(
            db, run_id=old_run, document_id=document, summary="Replaced"
        )
        run = add_run(db, document_id=document)
        self.signals = [
            add_signal(db, run_id=run, document_id=document, summary=summary)
            for summary in SUMMARIES
        ]
        first = db.get(ExtractedSignal, self.signals[0])
        assert first is not None
        first.company = "SK Hynix"
        first.supply_chain_node = "HBM"

        thesis = InvestmentThesis(title="AI capex", status="confirmed")
        db.add(thesis)
        db.flush()
        hbm = ThesisAssumption(
            thesis_id=thesis.id, description="HBM stays short.", importance="high"
        )
        power = ThesisAssumption(thesis_id=thesis.id, description="Power is scarce.")
        db.add_all([hbm, power])
        db.flush()
        self.thesis_id = thesis.id
        self.hbm = hbm.id
        self.power = power.id
        # Not in id order, as the registration's 7, 8, 6 is not.
        self.assumption_ids = (power.id, hbm.id)
        db.commit()

        s = self.signals
        # D: power is supported by s[2], s[3], s[5] and weakened by s[7];
        # hbm is supported by s[0] and weakened by s[1].
        self.verdicts: dict[tuple[int, int], str] = {
            (assumption, signal): "unclear"
            for assumption in self.assumption_ids
            for signal in s
        }
        for signal in (s[2], s[3], s[5]):
            self.verdicts[(power.id, signal)] = "support"
        self.verdicts[(power.id, s[7])] = "weaken"
        self.verdicts[(power.id, s[4])] = "neutral"
        self.verdicts[(hbm.id, s[0])] = "support"
        self.verdicts[(hbm.id, s[1])] = "weaken"

        self.settings = {
            "database": db.get_bind().url.database,
            "thesis_id": thesis.id,
            "assumption_ids": list(self.assumption_ids),
            "model": MODEL,
            "thinking_budget": BUDGET,
            "prompt_version_id": 7,
            "signal_pool_fingerprint": list(load_signal_pool(db).fingerprint),
        }
        self.eval_dir = tmp_path / "eval"
        self.oracle = self.eval_dir / "oracle-2026-12-14.jsonl"
        self.out = self.eval_dir / "long-context-test.json"
        self.trace_dir = tmp_path / "traces"

    def write_oracle(
        self,
        *,
        leave_out: tuple[int, int] | None = None,
        **changes: Any,
    ) -> None:
        header = {
            "kind": "header",
            "settings": {**self.settings, **changes},
            "pairs": len(self.verdicts),
        }
        lines = [header] + [
            {
                "kind": "judgment",
                "assumption_id": assumption,
                "signal_id": signal,
                "impact": impact,
                "impact_weight": "low",
                "reason": "Scripted.",
                "confidence_level": "high",
            }
            for (assumption, signal), impact in self.verdicts.items()
            if (assumption, signal) != leave_out
        ]
        self.eval_dir.mkdir(parents=True, exist_ok=True)
        self.oracle.write_text("".join(json.dumps(line) + "\n" for line in lines))


def record_prompt(db: Session) -> int:
    version = PromptVersion(
        name="select_candidates",
        version="v",
        task_type="candidate_selection",
        prompt_text=SELECT_CANDIDATES_PROMPT_TEMPLATE,
    )
    db.add(version)
    db.commit()
    return version.id


@pytest.fixture
def world(db: Session, tmp_path: Path) -> World:
    world = World(db, tmp_path)
    world.write_oracle()
    record_prompt(db)
    return world


def run(
    db: Session,
    world: World,
    selector: ScriptedSelector,
    **options: Any,
) -> dict[str, Any] | None:
    options.setdefault("execute", True)
    return run_baseline(
        db=db,
        provider_factory=lambda: selector,
        oracle_path=world.oracle,
        out=world.out,
        trace_dir=world.trace_dir,
        progress=lambda line: None,
        **options,
    )


def lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def by_id(report: dict[str, Any], assumption_id: int) -> dict[str, Any]:
    return next(
        item for item in report["assumptions"] if item["assumption_id"] == assumption_id
    )


# --- what a run makes and writes --------------------------------------------------


def test_a_check_calls_no_model_and_writes_nothing(
    db: Session, world: World, tmp_path: Path
) -> None:
    selector = ScriptedSelector([])

    assert run(db, world, selector, execute=False) is None

    assert selector.prompts == []
    assert not world.out.exists()
    assert not world.trace_dir.exists()


def test_calls_go_run_by_run_so_a_probe_covers_every_assumption(
    db: Session, world: World
) -> None:
    power, hbm = world.assumption_ids
    assert plan_calls((power, hbm), 3) == [
        (power, 1),
        (hbm, 1),
        (power, 2),
        (hbm, 2),
        (power, 3),
        (hbm, 3),
    ]

    report = run(db, world, ScriptedSelector([[], []]), limit=2)

    assert report is not None
    assert [len(item["runs"]) for item in report["assumptions"]] == [1, 1]
    assert report["calls_planned"] == 2


def test_each_run_reports_what_it_holds_of_d_by_direction(
    db: Session, world: World
) -> None:
    s = world.signals
    # Power: 2 of its 3 supports and its weaken, plus 2 outside D.
    # HBM: its support only.
    script = [[s[2], s[3], s[7], s[4], s[6]], [s[0]]] * 3

    report = run(db, world, ScriptedSelector(script))

    assert report is not None
    power = by_id(report, world.power)
    assert power["oracle"] == {"support": 3, "weaken": 1, "directed": 4}
    first = power["runs"][0]
    assert first["selected_ids"] == sorted([s[2], s[3], s[4], s[6], s[7]])
    assert first["selected"] == 5
    assert first["held"] == {"support": 2, "weaken": 1, "directed": 3}
    hbm = by_id(report, world.hbm)
    assert hbm["oracle"] == {"support": 1, "weaken": 1, "directed": 2}
    assert hbm["runs"][0]["held"] == {"support": 1, "weaken": 0, "directed": 1}
    assert [run["run"] for run in hbm["runs"]] == [1, 2, 3]


def test_ids_outside_the_pool_and_repeats_are_counted_and_dropped(
    db: Session, world: World
) -> None:
    s = world.signals
    returned = [s[2], s[2], 99999, world.replaced, s[5]]

    report = run(db, world, ScriptedSelector([returned, []]), limit=2)

    assert report is not None
    entry = by_id(report, world.power)["runs"][0]
    assert entry["selected_ids"] == [s[2], s[5]]
    assert entry["returned"] == 5
    assert entry["duplicates"] == 1
    # A replaced generation's signal is outside the pool as much as a made-up id.
    assert entry["outside_pool_ids"] == sorted([99999, world.replaced])
    assert entry["outside_pool"] == 2
    assert entry["held"]["directed"] == 2


def test_overlap_gives_pairwise_jaccard_and_the_ids_every_run_selected(
    db: Session, world: World
) -> None:
    s = world.signals
    script = [
        [s[2], s[3], s[7]],
        [],
        [s[2], s[3], s[5], s[6]],
        [],
        [s[2], s[7]],
        [],
    ]

    report = run(db, world, ScriptedSelector(script))

    assert report is not None
    agreed = by_id(report, world.power)["overlap"]
    assert agreed["runs_compared"] == [1, 2, 3]
    assert agreed["pairwise_jaccard"] == {
        "1-2": round(2 / 5, 4),
        "1-3": round(2 / 3, 4),
        "2-3": round(1 / 5, 4),
    }
    assert agreed["mean_jaccard"] == round((0.4 + 0.6667 + 0.2) / 3, 4)
    assert agreed["in_all_runs_ids"] == [s[2]]
    assert agreed["in_all_runs"] == 1
    assert agreed["in_any_run"] == 5
    assert agreed["held_by_all_runs"] == {"support": 1, "weaken": 0, "directed": 1}
    assert agreed["held_by_any_run"] == {"support": 3, "weaken": 1, "directed": 4}
    # Runs that selected nothing agree on nothing measurable.
    nothing = by_id(report, world.hbm)["overlap"]
    assert nothing["pairwise_jaccard"] == {"1-2": None, "1-3": None, "2-3": None}
    assert nothing["mean_jaccard"] is None


def test_jaccard_of_two_empty_selections_is_not_a_measured_one() -> None:
    assert jaccard(set(), set()) is None
    assert jaccard({1}, set()) == 0.0
    assert jaccard({1, 2}, {2, 3}) == round(1 / 3, 4)


def test_d_is_split_by_quarter_of_the_listing(db: Session, world: World) -> None:
    s = world.signals
    # Eight signals: quarters are s[0:2], s[2:4], s[4:6], s[6:8]. Power's D is
    # s[2], s[3] | s[5] | s[7]; the selection holds s[2] and s[7].
    report = run(db, world, ScriptedSelector([[s[2], s[7]], []]), limit=2)

    assert report is not None
    parts = by_id(report, world.power)["runs"][0]["held_by_listing_part"]
    assert parts == [
        {"directed": 0, "held": 0},
        {"directed": 2, "held": 1},
        {"directed": 1, "held": 0},
        {"directed": 1, "held": 1},
    ]


def test_a_failed_call_is_recorded_and_the_rest_continue(
    db: Session, world: World
) -> None:
    s = world.signals
    script = [RuntimeError("timed out"), [s[0]], [s[2]], [s[0]], [s[2]], [s[0]]]

    report = run(db, world, ScriptedSelector(script))

    assert report is not None
    power = by_id(report, world.power)
    failed = power["runs"][0]
    assert failed["ok"] is False
    assert failed["error_type"] == "RuntimeError"
    assert "selected_ids" not in failed
    # It came back before it failed, so it was billed and its usage is kept.
    assert failed["usage"]["input_tokens"] == 1000
    assert power["overlap"]["runs_compared"] == [2, 3]
    assert report["totals"]["calls"] == 6
    assert report["totals"]["failed"] == 1


def test_totals_add_up_the_usage_and_the_estimated_cost(
    db: Session, world: World
) -> None:
    report = run(db, world, ScriptedSelector([[]] * 6))

    assert report is not None
    totals = report["totals"]
    assert totals["input_tokens"] == 6000
    assert totals["output_tokens"] == 600
    # pricing.py: Flash input $0.20/M, output $0.60/M.
    assert totals["est_cost_usd"] == pytest.approx(6 * (1000 * 0.20 + 100 * 0.60) / 1e6)
    assert totals["latency_ms_p50"] is not None


def test_the_report_holds_ids_and_counts_but_no_signal_text(
    db: Session, world: World
) -> None:
    s = world.signals
    run(db, world, ScriptedSelector([[s[0], s[2]], [s[1]]] * 3))

    text = world.out.read_text()
    for summary in (*SUMMARIES, "Replaced", "SK Hynix", "HBM stays short."):
        assert summary not in text
    report = json.loads(text)
    assert report["settings"]["prompt_task_type"] == "candidate_selection"
    assert report["settings"]["runs_per_assumption"] == 3
    assert all("_directed" not in item for item in report["assumptions"])


def test_the_report_is_on_disk_after_every_call(db: Session, world: World) -> None:
    seen: list[int] = []

    def count_runs_so_far(call: int) -> None:
        if call:
            report = json.loads(world.out.read_text())
            seen.append(sum(len(item["runs"]) for item in report["assumptions"]))

    run(db, world, ScriptedSelector([[]] * 3, before_each=count_runs_so_far), limit=3)

    assert seen == [1, 2]
    assert not world.out.with_name(world.out.name + ".partial").exists()


def test_the_trace_records_each_call_under_the_prompt_version(
    db: Session, world: World
) -> None:
    report = run(db, world, ScriptedSelector([[]] * 6))

    assert report is not None
    trace_file = stored_path(report["trace_file"])
    assert trace_file.parent == world.trace_dir / "memory"
    events = lines(trace_file)
    calls = [event for event in events if event["event"] == "llm_call"]
    assert len(calls) == 6
    assert {call["task"] for call in calls} == {"select_candidates"}
    assert {call["prompt_version_id"] for call in calls} == {
        report["settings"]["prompt_version_id"]
    }
    assert report["settings"]["prompt_version_id"] is not None
    assert {event["trace_id"] for event in events} == {world.out.stem}


# --- the prompt -----------------------------------------------------------------


def test_the_prompt_lists_every_pooled_signal_once_and_the_assumption_last(
    db: Session, world: World
) -> None:
    selector = ScriptedSelector([[], []])

    run(db, world, selector, limit=2)

    prompt = selector.prompts[0]
    listing = prompt[prompt.index("<signals>\n") + 10 : prompt.index("\n</signals>")]
    rows = listing.split("\n")
    assert rows[0] == "id\tcompany\tsupply_chain_node\tsignal_type\tsummary"
    assert [int(row.split("\t")[0]) for row in rows[1:]] == world.signals
    assert all(len(row.split("\t")) == 5 for row in rows)
    assert (
        rows[1]
        == f"{world.signals[0]}\tSK Hynix\tHBM\tdemand_increase\tHBM orders rise"
    )
    # A field the signal lacks shows as a dash; a tab or a line break inside a
    # summary does not split its line.
    assert (
        rows[4] == f"{world.signals[3]}\t-\t-\tdemand_increase\tPower gear ships late"
    )
    assert "Replaced" not in prompt
    # The first call is the power assumption's; the second is HBM's.
    assert prompt.index("Power is scarce.") > prompt.index("</signals>")
    # The assumption in the form the judge's prompt shows it.
    power = db.get(ThesisAssumption, world.power)
    assert power is not None
    judged_form = json.dumps(build_assumption_context(power), indent=2)
    assert f"<assumption>\n{judged_form}\n</assumption>" in prompt
    assert "HBM stays short." not in prompt


def test_the_cache_prefix_is_everything_but_the_assumption(
    db: Session, world: World
) -> None:
    selector = ScriptedSelector([[], []])

    run(db, world, selector, limit=2)

    first, second = selector.prefixes
    assert first and first == second
    assert selector.prompts[0].startswith(first)
    assert selector.prompts[1].startswith(first)
    assert "</signals>" in first
    assert "AI capex" in first
    assert "Power is scarce." not in first


def test_a_cache_prefix_is_given_up_rather_than_guessed() -> None:
    no_marker = SELECT_CANDIDATES_PROMPT_TEMPLATE.replace("\n<assumption>\n", "\n")
    assert (
        build_select_candidates_cache_prefix(
            thesis_title="t", signal_listing="l", template=no_marker
        )
        == ""
    )

    twice = SELECT_CANDIDATES_PROMPT_TEMPLATE + "\n<assumption>\n"
    with pytest.raises(ValueError, match="ambiguous"):
        build_select_candidates_cache_prefix(
            thesis_title="t", signal_listing="l", template=twice
        )

    needs_assumption = "{{ assumption_json }}\n<assumption>\n{{ signal_listing }}"
    assert (
        build_select_candidates_cache_prefix(
            thesis_title="t", signal_listing="l", template=needs_assumption
        )
        == ""
    )


def test_a_listing_line_is_one_signal() -> None:
    listing = build_signal_listing(
        [
            {
                "id": 3,
                "company": None,
                "supply_chain_node": "  ",
                "signal_type": "capex",
                "summary": "two\nlines\tand  spaces ",
            }
        ]
    )

    assert listing.split("\n")[1] == "3\t-\t-\tcapex\ttwo lines and spaces"


def test_the_selection_prompt_can_be_recorded_as_a_version() -> None:
    assert register_prompt_version.TEMPLATES["candidate_selection"] == (
        "select_candidates",
        SELECT_CANDIDATES_PROMPT_TEMPLATE,
    )


# --- refusals -------------------------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"database": "ai_radar_dev"},
        {"model": "another-model"},
        {"thinking_budget": 0},
        {"signal_pool_fingerprint": [1052, 1385, 192605]},
    ],
    ids=lambda change: next(iter(change)),
)
def test_settings_that_differ_from_the_oracle_are_refused(
    db: Session, world: World, change: dict[str, Any]
) -> None:
    world.write_oracle(**change)
    selector = ScriptedSelector([[]] * 6)

    with pytest.raises(BaselineRefusedError, match=next(iter(change))):
        run(db, world, selector)

    assert selector.prompts == []
    assert not world.out.exists()


def test_an_unfinished_oracle_is_refused(db: Session, world: World) -> None:
    world.write_oracle(leave_out=(world.hbm, world.signals[4]))
    selector = ScriptedSelector([[]] * 6)

    with pytest.raises(BaselineRefusedError, match="7 of the 8"):
        run(db, world, selector)

    assert selector.prompts == []


def test_an_unrecorded_prompt_is_checked_but_not_run(
    db: Session, tmp_path: Path
) -> None:
    world = World(db, tmp_path)
    world.write_oracle()
    # Another text recorded for the task is another prompt, not this one.
    db.add(
        PromptVersion(
            name="select_candidates",
            version="older",
            task_type="candidate_selection",
            prompt_text="An earlier selection prompt.",
        )
    )
    db.commit()
    selector = ScriptedSelector([[]] * 6)
    said: list[str] = []

    run_baseline(
        db=db,
        provider_factory=lambda: selector,
        oracle_path=world.oracle,
        out=world.out,
        execute=False,
        trace_dir=world.trace_dir,
        progress=said.append,
    )
    assert any("not recorded" in line for line in said)

    with pytest.raises(BaselineRefusedError, match="candidate_selection"):
        run(db, world, selector)

    assert selector.prompts == []
    assert not world.out.exists()


def test_a_report_is_never_overwritten(db: Session, world: World) -> None:
    world.out.write_text("earlier\n")
    selector = ScriptedSelector([[]] * 6)

    with pytest.raises(BaselineRefusedError, match="never overwritten"):
        run(db, world, selector)

    assert selector.prompts == []
    assert world.out.read_text() == "earlier\n"


def test_the_oracle_is_found_only_when_it_is_the_only_one(tmp_path: Path) -> None:
    with pytest.raises(BaselineRefusedError, match="No oracle"):
        find_oracle(tmp_path)

    (tmp_path / "oracle-2026-12-14.jsonl").write_text("")
    assert find_oracle(tmp_path) == tmp_path / "oracle-2026-12-14.jsonl"

    (tmp_path / "oracle-2026-12-15.jsonl").write_text("")
    with pytest.raises(BaselineRefusedError, match="--oracle"):
        find_oracle(tmp_path)


def test_a_limit_below_one_is_refused_before_anything_runs() -> None:
    with pytest.raises(SystemExit) as stopped:
        long_context_baseline.main(["--limit", "0"])

    assert stopped.value.code == 2
