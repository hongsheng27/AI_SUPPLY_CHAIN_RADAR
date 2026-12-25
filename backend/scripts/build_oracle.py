"""Build the oracle: each evaluation assumption judged against every signal
(week-10.md §2.10, docs/learning/week-10-registration.md).

Candidate strategies are measured against the oracle: a pair the judge calls
support or weaken that a strategy never offered is a pair the strategy missed.
That holds only if the oracle is judged exactly as the product judges: the
same prompt, model, reasoning budget and signal pool. 10.21 registered all of
them before any result, so this script refuses to run when one differs,
rather than produce numbers that look comparable and are not.

It writes no ThesisImpact. Judgments go to a snapshot file under outputs/eval
(git-ignored: a reason can quote corpus text), one JSON line per pair after a
header line with the settings. A run cut short is resumed by running the
script again on the same file: judged pairs are skipped and failed pairs are
tried again, since an oracle with holes would count a miss as nothing.

Several calls run at once (D5 assumed one at a time, about 2.2 hours; 10.20
measured about 3.3 hours for 3,156 calls). Each worker thread has its own
provider, because a provider keeps the usage of its last call on itself and
two threads sharing one would record each other's tokens.

Without --execute it calls no model: it checks the settings and prints what
is judged and what is still owed.

    python -m backend.scripts.build_oracle                 # check, no calls
    python -m backend.scripts.build_oracle --execute --limit 6
    python -m backend.scripts.build_oracle --execute
"""

import argparse
import json
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field, fields
from datetime import UTC, date, datetime
from functools import partial
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import ROOT_DIR, SessionLocal
from backend.app.models import ExtractedSignal, InvestmentThesis, ThesisAssumption
from backend.app.schemas.thesis import ThesisImpactMappingResult, ThesisImpactType
from backend.app.services.common.run_trace import (
    TRACE_DIR,
    RunTrace,
    describe_error,
    trace_folder,
)
from backend.app.services.theses.candidate_generation import load_signal_pool
from backend.app.services.theses.evidence_mapping_service import (
    judge_prompt_version_id,
    repo_path,
    stored_path,
)
from backend.app.services.theses.thesis_service import map_signal_to_assumption

REGISTRATION = "docs/learning/week-10-registration.md"
EVAL_DIR = ROOT_DIR / "outputs" / "eval"

# The same task name as a mapping run's judge calls, so summarize_trace groups
# the two traces the same way.
JUDGE_TASK = "judge"

DEFAULT_WORKERS = 16
# The DeepInfra account allows 200 requests at once per model; staying far
# below leaves room for anything else using the key.
MAX_WORKERS = 64
DEFAULT_MAX_FAILURES = 20
PROGRESS_EVERY = 100

Pair = tuple[int, int]


class OracleRefusedError(Exception):
    """The oracle cannot be built or resumed as asked; nothing was called."""


@dataclass(frozen=True)
class OracleSettings:
    """What the judgments depend on. Two oracles compare only when every field
    matches."""

    database: str | None
    thesis_id: int
    # In the registration's order: direct, multi-hop, wording gap.
    assumption_ids: tuple[int, ...]
    model: str
    thinking_budget: int | None
    prompt_version_id: int | None
    signal_pool_fingerprint: tuple[int, int, int]

    def as_json(self) -> dict[str, object]:
        return {
            "database": self.database,
            "thesis_id": self.thesis_id,
            "assumption_ids": list(self.assumption_ids),
            "model": self.model,
            "thinking_budget": self.thinking_budget,
            "prompt_version_id": self.prompt_version_id,
            "signal_pool_fingerprint": list(self.signal_pool_fingerprint),
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "OracleSettings":
        return cls(
            database=data["database"],
            thesis_id=data["thesis_id"],
            assumption_ids=tuple(data["assumption_ids"]),
            model=data["model"],
            thinking_budget=data["thinking_budget"],
            prompt_version_id=data["prompt_version_id"],
            signal_pool_fingerprint=tuple(data["signal_pool_fingerprint"]),
        )


# docs/learning/week-10-registration.md §2, §3 and §5, registered 2026-12-14.
REGISTERED = OracleSettings(
    database="ai_radar_en",
    thesis_id=2,
    assumption_ids=(7, 8, 6),
    model="deepseek-ai/DeepSeek-V4.1-Flash-1017",
    thinking_budget=2048,
    prompt_version_id=7,
    signal_pool_fingerprint=(1052, 1385, 192605),
)


def differences(expected: OracleSettings, actual: OracleSettings) -> list[str]:
    return [
        f"{item.name}: {getattr(expected, item.name)!r} expected, "
        f"{getattr(actual, item.name)!r} now"
        for item in fields(OracleSettings)
        if getattr(expected, item.name) != getattr(actual, item.name)
    ]


@dataclass(frozen=True)
class OracleJob:
    """The thesis, assumptions and signals, read once and detached from the
    session, so worker threads never reach the database."""

    thesis: InvestmentThesis
    assumptions: tuple[ThesisAssumption, ...]
    signals: tuple[ExtractedSignal, ...]
    signal_pool_fingerprint: tuple[int, int, int]

    def pairs(self) -> list[Pair]:
        """Every (assumption, signal) pair, signal by signal.

        So any first part of the list covers each assumption about equally:
        a probe, or a run cut short, still samples all of them.
        """

        return [
            (assumption.id, signal.id)
            for signal in self.signals
            for assumption in self.assumptions
        ]


def load_job(
    db: Session,
    thesis_id: int,
    assumption_ids: tuple[int, ...],
) -> OracleJob:
    if len(set(assumption_ids)) != len(assumption_ids):
        raise OracleRefusedError(f"An assumption is named twice: {assumption_ids}.")

    thesis = db.get(InvestmentThesis, thesis_id)
    if thesis is None:
        raise OracleRefusedError(f"Thesis {thesis_id} does not exist.")

    assumptions = []
    for assumption_id in assumption_ids:
        assumption = db.get(ThesisAssumption, assumption_id)
        if assumption is None or assumption.thesis_id != thesis_id:
            raise OracleRefusedError(
                f"Assumption {assumption_id} is not an assumption of thesis "
                f"{thesis_id}."
            )
        assumptions.append(assumption)

    # The pool mapping runs draw from: the current generation, by id.
    pool = load_signal_pool(db)
    pool_ids = [signal.id for signal in pool.signals]
    by_id = {
        signal.id: signal
        for signal in db.scalars(
            select(ExtractedSignal).where(ExtractedSignal.id.in_(pool_ids))
        )
    }
    signals = tuple(by_id[signal_id] for signal_id in pool_ids)

    # Every column is loaded by now and nothing is committed, so nothing
    # expires. Detached, an attribute that was not loaded raises instead of
    # quietly using the session from another thread.
    for item in (thesis, *assumptions, *signals):
        db.expunge(item)

    return OracleJob(
        thesis=thesis,
        assumptions=tuple(assumptions),
        signals=signals,
        signal_pool_fingerprint=pool.fingerprint,
    )


@dataclass
class Snapshot:
    header: dict[str, Any] | None = None
    judgments: dict[Pair, dict[str, Any]] = field(default_factory=dict)
    # The last error of each pair that has no judgment yet.
    failures: dict[Pair, str] = field(default_factory=dict)


def read_snapshot(path: Path) -> Snapshot:
    """The snapshot so far. A last line without a newline is a write the
    process did not finish; it is left out here and cut off before the next
    run appends (cut_unfinished_line)."""

    snapshot = Snapshot()
    if not path.exists():
        return snapshot

    complete_lines = path.read_text(encoding="utf-8").split("\n")[:-1]

    for number, line in enumerate(complete_lines, start=1):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            raise OracleRefusedError(
                f"{path} line {number} is not JSON; the snapshot needs a look "
                "before anything is added to it."
            ) from None

        kind = record.get("kind")
        if number == 1:
            if kind != "header":
                raise OracleRefusedError(f"{path} does not start with a header.")
            snapshot.header = record
            continue

        pair = (record["assumption_id"], record["signal_id"])
        if kind == "judgment":
            snapshot.judgments[pair] = record
            snapshot.failures.pop(pair, None)
        elif kind == "failure":
            if pair not in snapshot.judgments:
                snapshot.failures[pair] = record["error"]
        else:
            raise OracleRefusedError(f"{path} line {number} has kind {kind!r}.")

    return snapshot


def cut_unfinished_line(path: Path) -> bool:
    """Drop a last line the process did not finish writing, so a new line
    does not join it. Returns whether anything was cut."""

    if not path.exists():
        return False

    data = path.read_bytes()
    if not data or data.endswith(b"\n"):
        return False

    path.write_bytes(data[: data.rfind(b"\n") + 1])
    return True


def owed_pairs(job: OracleJob, snapshot: Snapshot) -> list[Pair]:
    """Pairs with no judgment yet, failed ones included, in job order."""

    return [pair for pair in job.pairs() if pair not in snapshot.judgments]


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class SnapshotWriter:
    """Appends a line per pair, flushed at once, so a run that stops keeps
    every judgment it paid for. Used from the main thread only."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def write(self, record: dict[str, object]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")

    def judgment(self, pair: Pair, result: ThesisImpactMappingResult) -> None:
        assumption_id, signal_id = pair
        self.write(
            {
                "kind": "judgment",
                "assumption_id": assumption_id,
                "signal_id": signal_id,
                **result.model_dump(mode="json"),
                "judged_at": utc_now(),
            }
        )

    def failure(self, pair: Pair, error: str) -> None:
        assumption_id, signal_id = pair
        self.write(
            {
                "kind": "failure",
                "assumption_id": assumption_id,
                "signal_id": signal_id,
                "error": error,
                "failed_at": utc_now(),
            }
        )


class SharedTrace(RunTrace):
    """A RunTrace several threads write to, one whole line at a time."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._lock = threading.Lock()

    def record(
        self,
        event: str,
        *,
        parent_span_id: str | None = None,
        **fields: object,
    ) -> str:
        with self._lock:
            return super().record(event, parent_span_id=parent_span_id, **fields)


@dataclass
class RunTally:
    judged: int = 0
    failed: int = 0
    # Why the run stopped before its last pair; None when it did not.
    stopped: str | None = None


def judge_owed_pairs(
    *,
    job: OracleJob,
    pairs: Iterable[Pair],
    provider_factory: Callable[[], LLMProvider],
    workers: int,
    max_failures: int,
    writer: SnapshotWriter,
    trace: RunTrace,
    prompt_version_id: int | None,
    progress: Callable[[str], None] = print,
    clock: Callable[[], float] = time.monotonic,
) -> RunTally:
    """Judge the pairs, at most `workers` at a time.

    Pairs are handed out one at a time as calls finish, rather than all at
    once, so the run can stop early: after max_failures failures (a revoked
    key fails every call) or on Ctrl-C. Either way the calls already made are
    waited for and written down, since they are paid for.
    """

    assumptions = {assumption.id: assumption for assumption in job.assumptions}
    signals = {signal.id: signal for signal in job.signals}
    local = threading.local()

    def judge(pair: Pair) -> ThesisImpactMappingResult:
        provider = getattr(local, "provider", None)
        if provider is None:
            provider = local.provider = provider_factory()

        assumption_id, signal_id = pair
        return trace.llm_call(
            task=JUDGE_TASK,
            provider=provider,
            prompt_version_id=prompt_version_id,
            call=partial(
                map_signal_to_assumption,
                thesis=job.thesis,
                assumption=assumptions[assumption_id],
                signal=signals[signal_id],
                provider=provider,
            ),
        )

    pending = iter(pairs)
    in_flight: dict[Future[ThesisImpactMappingResult], Pair] = {}
    tally = RunTally()
    started = clock()

    def write_down(future: Future[ThesisImpactMappingResult], pair: Pair) -> None:
        assumption_id, signal_id = pair
        error = future.exception()

        if error is None:
            result = future.result()
            writer.judgment(pair, result)
            trace.pair(
                assumption_id=assumption_id,
                signal_id=signal_id,
                outcome="judged",
                impact=result.impact,
            )
            tally.judged += 1
        else:
            writer.failure(pair, describe_error(error))
            trace.pair(
                assumption_id=assumption_id, signal_id=signal_id, outcome="failed"
            )
            tally.failed += 1
            if tally.failed >= max_failures and tally.stopped is None:
                tally.stopped = (
                    f"{tally.failed} pairs failed in this run; stopped handing "
                    "out new pairs."
                )

        finished = tally.judged + tally.failed
        if finished % PROGRESS_EVERY == 0:
            progress(
                f"{finished} pairs: {tally.judged} judged, {tally.failed} failed, "
                f"{clock() - started:.0f} s"
            )

    with ThreadPoolExecutor(max_workers=workers) as executor:

        def hand_out() -> None:
            while tally.stopped is None and len(in_flight) < workers:
                pair = next(pending, None)
                if pair is None:
                    return
                in_flight[executor.submit(judge, pair)] = pair

        hand_out()
        while in_flight:
            try:
                done, _ = wait(in_flight, return_when=FIRST_COMPLETED)
            except KeyboardInterrupt:
                tally.stopped = "stopped by Ctrl-C."
                progress(f"Stopping: waiting for {len(in_flight)} calls already made.")
                continue

            for future in done:
                write_down(future, in_flight.pop(future))
            hand_out()

    return tally


def report_lines(job: OracleJob, snapshot: Snapshot) -> list[str]:
    """Counts per assumption: one row each, with what is still owed."""

    directions = [impact.value for impact in ThesisImpactType]
    lines = [
        "assumption  "
        + "  ".join(f"{name:>8}" for name in directions)
        + "    owed  (failed before)"
    ]

    for assumption in job.assumptions:
        counts = Counter(
            record["impact"]
            for (assumption_id, _), record in snapshot.judgments.items()
            if assumption_id == assumption.id
        )
        failed = sum(
            assumption_id == assumption.id for assumption_id, _ in snapshot.failures
        )
        owed = len(job.signals) - sum(counts.values())
        lines.append(
            f"{assumption.id:>10}  "
            + "  ".join(f"{counts[name]:>8}" for name in directions)
            + f"  {owed:>6}  ({failed})"
        )

    return lines


def current_settings(
    db: Session,
    job: OracleJob,
    provider: LLMProvider,
    assumption_ids: tuple[int, ...],
) -> OracleSettings:
    return OracleSettings(
        database=db.get_bind().url.database,
        thesis_id=job.thesis.id,
        assumption_ids=assumption_ids,
        model=getattr(provider, "model", None) or type(provider).__name__,
        thinking_budget=getattr(provider, "thinking_budget", None),
        prompt_version_id=judge_prompt_version_id(db),
        signal_pool_fingerprint=job.signal_pool_fingerprint,
    )


def run_oracle(
    *,
    db: Session,
    provider_factory: Callable[[], LLMProvider],
    registered: OracleSettings,
    out: Path,
    execute: bool,
    limit: int | None = None,
    workers: int = DEFAULT_WORKERS,
    max_failures: int = DEFAULT_MAX_FAILURES,
    trace_dir: Path = TRACE_DIR,
    progress: Callable[[str], None] = print,
) -> RunTally | None:
    """Check the settings, then judge what is owed when execute is set.

    Returns None for a check without calls.
    """

    job = load_job(db, registered.thesis_id, registered.assumption_ids)
    # Built for the check only: it reads the environment and calls nothing.
    settings = current_settings(db, job, provider_factory(), registered.assumption_ids)

    changed = differences(registered, settings)
    if changed:
        raise OracleRefusedError(
            f"Settings differ from the registration ({REGISTRATION}): "
            + "; ".join(changed)
        )

    snapshot = read_snapshot(out)
    if snapshot.header is not None:
        changed = differences(
            OracleSettings.from_json(snapshot.header["settings"]), settings
        )
        if changed:
            raise OracleRefusedError(
                f"{out} was judged under other settings: " + "; ".join(changed)
            )

    owed = owed_pairs(job, snapshot)
    batch = owed[:limit] if limit is not None else owed

    progress(f"Snapshot: {repo_path(out)}")
    progress(
        f"{len(job.pairs())} pairs ({len(job.assumptions)} assumptions x "
        f"{len(job.signals)} signals): {len(snapshot.judgments)} judged, "
        f"{len(owed)} owed, {len(snapshot.failures)} of them failed before."
    )
    for line in report_lines(job, snapshot):
        progress(line)

    if not execute:
        progress(
            f"Check only, no model called. --execute judges {len(batch)} pairs "
            f"with {workers} calls at a time."
        )
        return None

    if not batch:
        progress("Nothing owed.")
        return RunTally()

    if cut_unfinished_line(out):
        progress("Cut an unfinished last line left by a run that stopped.")

    writer = SnapshotWriter(out)
    if snapshot.header is None:
        trace_path = trace_folder(settings.database, trace_dir) / f"{out.stem}.jsonl"
        writer.write(
            {
                "kind": "header",
                "settings": settings.as_json(),
                "registration": REGISTRATION,
                "pairs": len(job.pairs()),
                "trace_file": repo_path(trace_path),
                "created_at": utc_now(),
            }
        )
    else:
        trace_path = stored_path(snapshot.header["trace_file"])

    trace = SharedTrace(trace_path, trace_id=out.stem)
    trace.record("oracle_batch", owed=len(owed), batch=len(batch), workers=workers)

    tally = judge_owed_pairs(
        job=job,
        pairs=batch,
        provider_factory=provider_factory,
        workers=workers,
        max_failures=max_failures,
        writer=writer,
        trace=trace,
        prompt_version_id=settings.prompt_version_id,
        progress=progress,
    )

    progress(
        f"This run: {tally.judged} judged, {tally.failed} failed."
        + (f" {tally.stopped}" if tally.stopped else "")
    )
    for line in report_lines(job, read_snapshot(out)):
        progress(line)
    progress(
        "Cost and latency: python -m backend.scripts.summarize_trace "
        f"{repo_path(trace_path)}"
    )

    return tally


def default_out(directory: Path, today: date) -> Path:
    """The one snapshot already started, or a new one dated today.

    So a run resumed the next day continues the same file instead of
    starting a second oracle.
    """

    existing = sorted(directory.glob("oracle-*.jsonl"))
    if len(existing) > 1:
        names = ", ".join(path.name for path in existing)
        raise OracleRefusedError(
            f"Several oracle snapshots in {repo_path(directory)} ({names}); "
            "name one with --out."
        )
    if existing:
        return existing[0]

    return directory / f"oracle-{today.isoformat()}.jsonl"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Judge each evaluation assumption against every signal."
    )
    parser.add_argument("--out", type=Path, help="Snapshot file to start or resume.")
    parser.add_argument(
        "--execute", action="store_true", help="Call the model (billed)."
    )
    parser.add_argument("--limit", type=int, help="Judge at most this many pairs.")
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    parser.add_argument("--max-failures", type=int, default=DEFAULT_MAX_FAILURES)
    args = parser.parse_args(argv)

    if not 1 <= args.workers <= MAX_WORKERS:
        parser.error(f"--workers must be from 1 to {MAX_WORKERS}.")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1.")
    if args.max_failures < 1:
        parser.error("--max-failures must be at least 1.")

    try:
        out = args.out or default_out(EVAL_DIR, datetime.now(UTC).astimezone().date())
        with SessionLocal() as db:
            tally = run_oracle(
                db=db,
                provider_factory=build_llm_provider,
                registered=REGISTERED,
                out=out,
                execute=args.execute,
                limit=args.limit,
                workers=args.workers,
                max_failures=args.max_failures,
            )
    except OracleRefusedError as error:
        raise SystemExit(f"Refused: {error}") from None

    if tally is not None and tally.stopped:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
