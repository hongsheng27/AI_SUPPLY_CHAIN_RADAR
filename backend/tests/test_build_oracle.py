"""The oracle script (week-10.md §2.10): every evaluation assumption judged
against every signal into a snapshot file, never into ThesisImpact.

Runs on an in-memory database with a scripted judge; the snapshot and the
trace go to a temporary folder.
"""

import itertools
import json
import threading
import time
from collections.abc import Generator
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.ai.prompts.map_thesis_impact import THESIS_IMPACT_PROMPT_TEMPLATE
from backend.app.ai.providers.base import LLMProvider
from backend.app.core.database import Base
from backend.app.models import (
    InvestmentThesis,
    PromptVersion,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.services.theses.candidate_generation import load_signal_pool
from backend.scripts import build_oracle
from backend.scripts.build_oracle import (
    OracleRefusedError,
    OracleSettings,
    default_out,
    load_job,
    read_snapshot,
    run_oracle,
)
from backend.tests.test_candidate_generation import add_document, add_run, add_signal
from backend.tests.test_evidence_mapping_open import TABLES

MODEL = "test-judge"


class ScriptedJudge(LLMProvider):
    """Weakens on the signal about dropping prices, supports the rest.

    Every call gets a number, reported as its output tokens, so a trace line
    shows which call it describes. Instances share the list of calls.
    """

    model = MODEL
    thinking_budget = 0
    numbers = itertools.count(1)

    def __init__(
        self,
        calls: list[int],
        *,
        fails_on: str | None = None,
        delay: float = 0.0,
    ) -> None:
        self.calls = calls
        self.fails_on = fails_on
        self.delay = delay
        self.last_usage: dict[str, int] | None = None

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict[str, Any]:
        number = next(self.numbers)
        self.calls.append(number)
        self.last_usage = {"input_tokens": 1, "output_tokens": number}
        # Long enough for another thread to call the same provider in between.
        time.sleep(self.delay)

        if self.fails_on and self.fails_on in prompt:
            raise RuntimeError("the judge timed out")

        return {
            "impact": "weaken" if "prices drop" in prompt else "support",
            "impact_weight": "high",
            "reason": "The signal speaks to the assumption.",
            "confidence_level": "high",
        }


class Judges:
    """A provider factory that keeps every provider it made."""

    def __init__(self, **options: Any) -> None:
        self.calls: list[int] = []
        self.made: list[ScriptedJudge] = []
        self.options = options

    def __call__(self) -> ScriptedJudge:
        judge = ScriptedJudge(self.calls, **self.options)
        self.made.append(judge)
        return judge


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


SUMMARIES = ("HBM orders rise", "DRAM prices drop", "PCB lead times grow", "Power")


def register_judge_prompt(db: Session) -> int:
    version = PromptVersion(
        name="map_thesis_impact",
        version="v",
        task_type="thesis_impact",
        prompt_text=THESIS_IMPACT_PROMPT_TEMPLATE,
    )
    db.add(version)
    db.commit()
    return version.id


def seed(db: Session, extra_signals: int = 0) -> OracleSettings:
    """Two assumptions over four or more signals, one pair already in
    ThesisImpact; returns the settings that match it."""

    document = add_document(db)
    run = add_run(db, document_id=document)
    summaries = [*SUMMARIES, *(f"Signal {n}" for n in range(extra_signals))]
    signal_ids = [
        add_signal(db, run_id=run, document_id=document, summary=summary)
        for summary in summaries
    ]

    thesis = InvestmentThesis(title="AI capex", status="confirmed")
    db.add(thesis)
    db.flush()
    hbm = ThesisAssumption(thesis_id=thesis.id, description="HBM stays short.")
    power = ThesisAssumption(thesis_id=thesis.id, description="Power is scarce.")
    db.add_all([hbm, power])
    db.flush()
    db.add(
        ThesisImpact(
            thesis_id=thesis.id,
            assumption_id=hbm.id,
            signal_id=signal_ids[0],
            impact="support",
            impact_weight="high",
        )
    )
    db.commit()

    return OracleSettings(
        database=db.get_bind().url.database,
        thesis_id=thesis.id,
        # Not in id order, as the registration's 7, 8, 6 is not.
        assumption_ids=(power.id, hbm.id),
        model=MODEL,
        thinking_budget=0,
        prompt_version_id=register_judge_prompt(db),
        signal_pool_fingerprint=load_signal_pool(db).fingerprint,
    )


def run(
    db: Session,
    settings: OracleSettings,
    judges: Judges,
    out: Path,
    **options: Any,
) -> build_oracle.RunTally | None:
    options.setdefault("execute", True)
    options.setdefault("workers", 1)
    return run_oracle(
        db=db,
        provider_factory=judges,
        registered=settings,
        out=out,
        trace_dir=out.parent / "traces",
        progress=lambda line: None,
        **options,
    )


def lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def impact_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(ThesisImpact))


# --- order --------------------------------------------------------------------


def test_pairs_go_signal_by_signal_in_the_registered_assumption_order(
    db: Session,
) -> None:
    settings = seed(db)
    job = load_job(db, settings.thesis_id, settings.assumption_ids)
    power, hbm = settings.assumption_ids
    first, second = (signal.id for signal in job.signals[:2])

    assert job.pairs()[:4] == [
        (power, first),
        (hbm, first),
        (power, second),
        (hbm, second),
    ]
    assert len(job.pairs()) == 2 * len(SUMMARIES)


def test_a_probe_covers_every_assumption(db: Session, tmp_path: Path) -> None:
    settings = seed(db)
    out = tmp_path / "oracle.jsonl"

    run(db, settings, Judges(), out, limit=2)

    judged = {record["assumption_id"] for record in lines(out)[1:]}
    assert judged == set(settings.assumption_ids)


# --- what a run writes ----------------------------------------------------------


def test_a_check_calls_no_model_and_writes_nothing(db: Session, tmp_path: Path) -> None:
    settings = seed(db)
    judges = Judges()
    out = tmp_path / "oracle.jsonl"

    tally = run(db, settings, judges, out, execute=False)

    assert tally is None
    assert judges.calls == []
    assert not out.exists()
    assert not (tmp_path / "traces").exists()


def test_every_pair_is_judged_into_the_snapshot_and_none_into_thesis_impact(
    db: Session, tmp_path: Path
) -> None:
    settings = seed(db)
    judges = Judges()
    out = tmp_path / "oracle.jsonl"
    before = impact_count(db)

    tally = run(db, settings, judges, out)

    assert tally == build_oracle.RunTally(judged=8, failed=0, stopped=None)
    assert impact_count(db) == before
    header, *judgments = lines(out)
    assert header["kind"] == "header"
    assert header["settings"] == settings.as_json()
    assert header["pairs"] == 8
    # The pair already in ThesisImpact is judged too: the oracle is exhaustive.
    assert len({(r["assumption_id"], r["signal_id"]) for r in judgments}) == 8
    falls = [r for r in judgments if r["impact"] == "weaken"]
    assert len(falls) == 2
    assert {r["kind"] for r in judgments} == {"judgment"}
    assert set(judgments[0]) >= {
        "impact",
        "impact_weight",
        "reason",
        "confidence_level",
    }


def test_the_trace_records_each_call_and_pair(db: Session, tmp_path: Path) -> None:
    settings = seed(db)
    out = tmp_path / "oracle.jsonl"

    run(db, settings, Judges(), out)

    trace_file = Path(lines(out)[0]["trace_file"])
    if not trace_file.is_absolute():
        trace_file = build_oracle.ROOT_DIR / trace_file
    assert trace_file.parent == tmp_path / "traces" / "memory"
    events = lines(trace_file)
    calls = [e for e in events if e["event"] == "llm_call"]
    pairs = [e for e in events if e["event"] == "pair"]
    assert len(calls) == len(pairs) == 8
    assert {c["task"] for c in calls} == {"judge"}
    assert {c["prompt_version_id"] for c in calls} == {settings.prompt_version_id}
    assert {e["trace_id"] for e in events} == {"oracle"}


# --- resuming -----------------------------------------------------------------


def test_a_second_run_judges_only_what_the_first_left(
    db: Session, tmp_path: Path
) -> None:
    settings = seed(db)
    judges = Judges()
    out = tmp_path / "oracle.jsonl"

    run(db, settings, judges, out, limit=3)
    run(db, settings, judges, out)
    tally = run(db, settings, judges, out)

    assert len(judges.calls) == 8
    assert tally == build_oracle.RunTally()
    assert len(read_snapshot(out).judgments) == 8
    assert [r["kind"] for r in lines(out)].count("header") == 1


def test_failed_pairs_are_tried_again_and_only_they(
    db: Session, tmp_path: Path
) -> None:
    settings = seed(db)
    out = tmp_path / "oracle.jsonl"

    first = run(db, settings, Judges(fails_on="DRAM"), out)
    assert first == build_oracle.RunTally(judged=6, failed=2, stopped=None)
    assert len(read_snapshot(out).failures) == 2

    judges = Judges()
    second = run(db, settings, judges, out)

    assert len(judges.calls) == 2
    assert second == build_oracle.RunTally(judged=2, failed=0, stopped=None)
    snapshot = read_snapshot(out)
    assert len(snapshot.judgments) == 8
    assert snapshot.failures == {}


def test_too_many_failures_stop_handing_out_pairs(db: Session, tmp_path: Path) -> None:
    settings = seed(db)
    judges = Judges(fails_on="AI capex")
    out = tmp_path / "oracle.jsonl"

    tally = run(db, settings, judges, out, max_failures=2)

    assert len(judges.calls) == 2
    assert tally is not None and tally.failed == 2
    assert tally.stopped is not None
    assert len(read_snapshot(out).failures) == 2


def test_an_unfinished_last_line_is_cut_before_the_next_run(
    db: Session, tmp_path: Path
) -> None:
    settings = seed(db)
    out = tmp_path / "oracle.jsonl"
    run(db, settings, Judges(), out, limit=2)
    with out.open("a") as file:
        file.write('{"kind": "judgment", "assumption_')

    assert len(read_snapshot(out).judgments) == 2

    run(db, settings, Judges(), out)

    assert len(lines(out)) == 1 + 8
    assert len(read_snapshot(out).judgments) == 8


def test_a_broken_line_inside_the_snapshot_is_refused(
    db: Session, tmp_path: Path
) -> None:
    settings = seed(db)
    out = tmp_path / "oracle.jsonl"
    run(db, settings, Judges(), out, limit=2)
    header, *rest = out.read_text().splitlines()
    out.write_text("\n".join([header, "not json", *rest]) + "\n")
    judges = Judges()

    with pytest.raises(OracleRefusedError, match="line 2"):
        run(db, settings, judges, out)

    assert judges.calls == []


# --- refusals -----------------------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"database": "ai_radar_dev"},
        {"model": "another-model"},
        {"thinking_budget": 2048},
        {"prompt_version_id": 999},
        {"signal_pool_fingerprint": (1052, 1385, 192605)},
    ],
    ids=lambda change: next(iter(change)),
)
def test_settings_that_differ_from_the_registration_are_refused(
    db: Session, tmp_path: Path, change: dict[str, Any]
) -> None:
    registered = replace(seed(db), **change)
    judges = Judges()
    out = tmp_path / "oracle.jsonl"

    with pytest.raises(OracleRefusedError, match=next(iter(change))):
        run(db, registered, judges, out)

    assert judges.calls == []
    assert not out.exists()


def test_a_snapshot_judged_under_another_prompt_is_not_resumed(
    db: Session, tmp_path: Path
) -> None:
    settings = seed(db)
    out = tmp_path / "oracle.jsonl"
    run(db, settings, Judges(), out, limit=2)

    # The same template recorded again is a new version id.
    new_settings = replace(settings, prompt_version_id=register_judge_prompt(db))
    judges = Judges()

    with pytest.raises(OracleRefusedError, match="prompt_version_id"):
        run(db, new_settings, judges, out)

    assert judges.calls == []


def test_an_assumption_of_another_thesis_is_refused(db: Session) -> None:
    settings = seed(db)
    other = InvestmentThesis(title="Other", status="confirmed")
    db.add(other)
    db.flush()
    stranger = ThesisAssumption(thesis_id=other.id, description="Elsewhere.")
    db.add(stranger)
    db.commit()

    with pytest.raises(OracleRefusedError, match=f"Assumption {stranger.id}"):
        load_job(db, settings.thesis_id, (settings.assumption_ids[0], stranger.id))


def test_an_assumption_named_twice_is_refused(db: Session) -> None:
    settings = seed(db)
    twice = (settings.assumption_ids[0],) * 2

    with pytest.raises(OracleRefusedError, match="twice"):
        load_job(db, settings.thesis_id, twice)


# --- several calls at once ------------------------------------------------------


def test_each_worker_thread_records_its_own_calls_usage(
    db: Session, tmp_path: Path
) -> None:
    settings = seed(db, extra_signals=8)
    judges = Judges(delay=0.02)
    out = tmp_path / "oracle.jsonl"

    run(db, settings, judges, out, workers=4)

    trace_file = build_oracle.stored_path(lines(out)[0]["trace_file"])
    recorded = [
        event["output_tokens"]
        for event in lines(trace_file)
        if event["event"] == "llm_call"
    ]
    # A provider shared between threads would report another call's number.
    assert sorted(recorded) == sorted(judges.calls)
    assert len(set(recorded)) == len(recorded) == 24
    # One for the settings check, then at most one per worker thread.
    assert len(judges.made) <= 1 + 4
    assert len(read_snapshot(out).judgments) == 24


def test_workers_judge_at_the_same_time(db: Session, tmp_path: Path) -> None:
    settings = seed(db, extra_signals=8)
    busy = 0
    most = 0
    lock = threading.Lock()

    class Overlapping(ScriptedJudge):
        def generate_tool_input(self, **kwargs: Any) -> dict[str, Any]:
            nonlocal busy, most
            with lock:
                busy += 1
                most = max(most, busy)
            try:
                return super().generate_tool_input(**kwargs)
            finally:
                with lock:
                    busy -= 1

    calls: list[int] = []
    run_oracle(
        db=db,
        provider_factory=lambda: Overlapping(calls, delay=0.02),
        registered=settings,
        out=tmp_path / "oracle.jsonl",
        execute=True,
        workers=4,
        trace_dir=tmp_path / "traces",
        progress=lambda line: None,
    )

    assert most == 4


# --- choosing the file ----------------------------------------------------------


def test_the_default_file_is_the_one_already_started(tmp_path: Path) -> None:
    today = date(2026, 12, 15)

    assert default_out(tmp_path, today) == tmp_path / "oracle-2026-12-15.jsonl"

    (tmp_path / "oracle-2026-12-14.jsonl").write_text("")
    assert default_out(tmp_path, today) == tmp_path / "oracle-2026-12-14.jsonl"

    (tmp_path / "oracle-2026-12-15.jsonl").write_text("")
    with pytest.raises(OracleRefusedError, match="--out"):
        default_out(tmp_path, today)


@pytest.mark.parametrize(
    "argv",
    [
        ["--workers", "0"],
        ["--workers", "65"],
        ["--limit", "0"],
        ["--max-failures", "0"],
    ],
)
def test_out_of_range_options_are_refused_before_anything_runs(
    argv: list[str],
) -> None:
    with pytest.raises(SystemExit) as stopped:
        build_oracle.main(argv)

    assert stopped.value.code == 2
