"""The long-context baseline, 10.24 (week-10.md §2.10, comparison 3).

Instead of picking candidates by rules, put every pooled signal's id, company,
node, type and summary into one prompt per assumption and let the model
select the ids that may support or weaken it. Measured against the oracle: of
the pairs the judge calls support or weaken (D), how many a selection holds,
and how many signals it selects (|C|, the judging cost it would cause).

One answer from a model is one sample, so each evaluation assumption is run
3 times (registered in 10.21) and the report gives how far the runs agree:
pairwise Jaccard and the ids every run selected.

The oracle snapshot is the yardstick, so this script refuses to run when the
database, the signal pool, the model or the reasoning budget differ from the
oracle's header: a selection made over another pool, or by another model,
would be compared with judgments it never had the chance to match.

It writes no ThesisImpact and judges nothing. The report holds ids and counts
only, no signal text, and goes under outputs/eval (git-ignored) beside the
oracle. It is rewritten after every call, so a run cut short keeps what it
paid for.

Without --execute it calls no model: it checks the settings and prints the
size of each prompt.

    python -m backend.scripts.long_context_baseline                 # check
    python -m backend.scripts.long_context_baseline --execute --limit 1
    python -m backend.scripts.long_context_baseline --execute
"""

import argparse
import json
import statistics
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from itertools import combinations
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.ai.pricing import estimate_cost_usd
from backend.app.ai.prompts.select_candidates import (
    SELECT_CANDIDATES_PROMPT_TEMPLATE,
    SELECT_CANDIDATES_TOOL_NAME,
    CandidateSelection,
    build_select_candidates_cache_prefix,
    build_select_candidates_prompt,
    build_select_candidates_tool,
    build_signal_listing,
)
from backend.app.ai.providers.base import LLMProvider
from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.models import (
    ExtractedSignal,
    InvestmentThesis,
    PromptVersion,
    ThesisAssumption,
)
from backend.app.services.common.run_trace import (
    TRACE_DIR,
    USAGE_KEYS,
    RunTrace,
    trace_folder,
)
from backend.app.services.theses.evidence_mapping_service import repo_path
from backend.app.services.theses.thesis_service import build_assumption_context
from backend.scripts.build_oracle import (
    EVAL_DIR,
    REGISTRATION,
    OracleJob,
    OracleRefusedError,
    OracleSettings,
    load_job,
    read_snapshot,
)

TASK = "select_candidates"
PROMPT_TASK_TYPE = "candidate_selection"

# docs/learning/week-10-registration.md §5: the same model, 3 runs per
# evaluation assumption.
RUNS_PER_ASSUMPTION = 3

# The two directions that make a pair part of D.
DIRECTIONS = ("support", "weaken")

# The oracle header's settings that a selection must share to be compared
# with it. The judge's prompt version is not among them: this call uses its
# own prompt, and the snapshot fixes what the judge said.
SHARED_SETTINGS = ("database", "model", "thinking_budget", "signal_pool_fingerprint")

# D is split by where its signals sit in the listing, to show whether a part
# of a long prompt is read less carefully than the rest.
LISTING_PARTS = 4

Call = tuple[int, int]


class BaselineRefusedError(Exception):
    """The baseline cannot run as asked; nothing was called."""


@dataclass(frozen=True)
class Oracle:
    path: Path
    settings: OracleSettings
    # assumption id -> the signal ids judged for it, whatever the impact.
    judged: dict[int, frozenset[int]]
    # assumption id -> direction -> the signal ids the judge put there.
    directed: dict[int, dict[str, frozenset[int]]]


def find_oracle(directory: Path) -> Path:
    """The one oracle snapshot in the folder."""

    found = sorted(directory.glob("oracle-*.jsonl"))
    if not found:
        raise BaselineRefusedError(f"No oracle snapshot in {repo_path(directory)}.")
    if len(found) > 1:
        names = ", ".join(path.name for path in found)
        raise BaselineRefusedError(
            f"Several oracle snapshots in {repo_path(directory)} ({names}); "
            "name one with --oracle."
        )
    return found[0]


def load_oracle(path: Path) -> Oracle:
    try:
        snapshot = read_snapshot(path)
    except OracleRefusedError as error:
        raise BaselineRefusedError(str(error)) from None

    if snapshot.header is None:
        raise BaselineRefusedError(f"{repo_path(path)} has no header.")

    settings = OracleSettings.from_json(snapshot.header["settings"])
    judged: dict[int, set[int]] = {
        assumption_id: set() for assumption_id in settings.assumption_ids
    }
    directed: dict[int, dict[str, set[int]]] = {
        assumption_id: {direction: set() for direction in DIRECTIONS}
        for assumption_id in settings.assumption_ids
    }
    for (assumption_id, signal_id), record in snapshot.judgments.items():
        if assumption_id not in judged:
            continue
        judged[assumption_id].add(signal_id)
        if record["impact"] in DIRECTIONS:
            directed[assumption_id][record["impact"]].add(signal_id)

    return Oracle(
        path=path,
        settings=settings,
        judged={assumption_id: frozenset(ids) for assumption_id, ids in judged.items()},
        directed={
            assumption_id: {
                direction: frozenset(ids) for direction, ids in by_direction.items()
            }
            for assumption_id, by_direction in directed.items()
        },
    )


def check_oracle_complete(oracle: Oracle, job: OracleJob) -> None:
    """Every pair of the pool judged. A hole in the oracle would count a
    selected signal the judge never saw as a miss of nothing."""

    pool = {signal.id for signal in job.signals}
    for assumption_id in oracle.settings.assumption_ids:
        judged = oracle.judged[assumption_id]
        if judged != pool:
            raise BaselineRefusedError(
                f"The oracle judged {len(judged & pool)} of the {len(pool)} pooled "
                f"signals for assumption {assumption_id}; finish it first "
                "(build_oracle resumes)."
            )


def setting_differences(
    oracle: OracleSettings, current: dict[str, object]
) -> list[str]:
    return [
        f"{name}: {getattr(oracle, name)!r} in the oracle, {current[name]!r} now"
        for name in SHARED_SETTINGS
        if getattr(oracle, name) != current[name]
    ]


def selection_prompt_version_id(db: Session) -> int | None:
    """The recorded version of the selection template in code, matched on the
    text as the judge's is (judge_prompt_version_id)."""

    return db.scalar(
        select(PromptVersion.id)
        .where(
            PromptVersion.task_type == PROMPT_TASK_TYPE,
            PromptVersion.prompt_text == SELECT_CANDIDATES_PROMPT_TEMPLATE,
        )
        .order_by(PromptVersion.id.desc())
        .limit(1)
    )


def listing_of(signals: Iterable[ExtractedSignal]) -> str:
    return build_signal_listing(
        {
            "id": signal.id,
            "company": signal.company,
            "supply_chain_node": signal.supply_chain_node,
            "signal_type": signal.signal_type,
            "summary": signal.summary,
        }
        for signal in signals
    )


def plan_calls(assumption_ids: tuple[int, ...], runs: int) -> list[Call]:
    """(assumption, run) in run order: every assumption's first run before any
    second run, so a probe or a run cut short covers each assumption."""

    return [
        (assumption_id, run)
        for run in range(1, runs + 1)
        for assumption_id in assumption_ids
    ]


def select_candidates(
    *,
    thesis: InvestmentThesis,
    assumption: ThesisAssumption,
    listing: str,
    provider: LLMProvider,
) -> CandidateSelection:
    assumption_context = build_assumption_context(assumption)
    raw = provider.generate_tool_input(
        prompt=build_select_candidates_prompt(
            thesis_title=thesis.title,
            assumption=assumption_context,
            signal_listing=listing,
        ),
        tool=build_select_candidates_tool(),
        tool_name=SELECT_CANDIDATES_TOOL_NAME,
        # Rules, signals and title are the same on every call of this run.
        cache_prefix=build_select_candidates_cache_prefix(
            thesis_title=thesis.title, signal_listing=listing
        ),
    )
    return CandidateSelection.model_validate(raw)


@dataclass(frozen=True)
class CleanSelection:
    selected: list[int]
    outside_pool: list[int]
    returned: int
    duplicates: int


def clean_selection(returned: list[int], pool: set[int]) -> CleanSelection:
    """The selected ids in the pool, once each. An id outside the pool is one
    the model made up or misread; it is counted and dropped."""

    unique = set(returned)
    return CleanSelection(
        selected=sorted(unique & pool),
        outside_pool=sorted(unique - pool),
        returned=len(returned),
        duplicates=len(returned) - len(unique),
    )


def held(
    selected: Iterable[int], directed: dict[str, frozenset[int]]
) -> dict[str, int]:
    """How many of D the ids hold, by direction and in all."""

    chosen = set(selected)
    counts = {direction: len(chosen & directed[direction]) for direction in DIRECTIONS}
    counts["directed"] = sum(counts.values())
    return counts


def held_by_listing_part(
    selected: Iterable[int],
    directed: dict[str, frozenset[int]],
    pool_order: list[int],
) -> list[dict[str, int]]:
    """D and what the selection holds of it, by quarter of the listing."""

    chosen = set(selected)
    wanted = set().union(*directed.values())
    size = len(pool_order)
    parts = []
    for part in range(LISTING_PARTS):
        ids = set(
            pool_order[
                part * size // LISTING_PARTS : (part + 1) * size // LISTING_PARTS
            ]
        )
        parts.append(
            {"directed": len(ids & wanted), "held": len(ids & wanted & chosen)}
        )
    return parts


def jaccard(first: set[int], second: set[int]) -> float | None:
    """None when both are empty: agreement on nothing is not a measured 1."""

    union = first | second
    if not union:
        return None
    return round(len(first & second) / len(union), 4)


def overlap(
    runs: dict[int, list[int]], directed: dict[str, frozenset[int]]
) -> dict[str, Any]:
    """How far the runs that came back agree."""

    sets = {run: set(ids) for run, ids in sorted(runs.items())}
    pairwise = {
        f"{first}-{second}": jaccard(sets[first], sets[second])
        for first, second in combinations(sets, 2)
    }
    measured = [value for value in pairwise.values() if value is not None]
    in_all = set.intersection(*sets.values()) if sets else set()
    in_any = set.union(*sets.values()) if sets else set()

    return {
        "runs_compared": list(sets),
        "pairwise_jaccard": pairwise,
        "mean_jaccard": round(statistics.mean(measured), 4) if measured else None,
        "in_all_runs_ids": sorted(in_all),
        "in_all_runs": len(in_all),
        "in_any_run": len(in_any),
        "held_by_all_runs": held(in_all, directed),
        "held_by_any_run": held(in_any, directed),
    }


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def write_report(path: Path, report: dict[str, Any]) -> None:
    """Whole or not at all: written beside and moved into place."""

    path.parent.mkdir(parents=True, exist_ok=True)
    partial_path = path.with_name(path.name + ".partial")
    partial_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    partial_path.replace(path)


def summarize(report: dict[str, Any]) -> None:
    """Fill in each assumption's overlap and the totals from the runs so far."""

    calls = [run for item in report["assumptions"] for run in item["runs"]]
    for item in report["assumptions"]:
        directed = item["_directed"]
        item["overlap"] = overlap(
            {run["run"]: run["selected_ids"] for run in item["runs"] if run["ok"]},
            directed,
        )

    latencies = [run["latency_ms"] for run in calls]
    # A call that failed before the provider answered reports no usage and was
    # not billed; a model without a recorded price gives no estimate at all.
    costs = [run["est_cost_usd"] for run in calls if run["est_cost_usd"] is not None]
    report["totals"] = {
        "calls": len(calls),
        "failed": sum(not run["ok"] for run in calls),
        **{key: sum(run["usage"].get(key) or 0 for run in calls) for key in USAGE_KEYS},
        "est_cost_usd": round(sum(costs), 6) if costs else None,
        "latency_ms_p50": round(statistics.median(latencies), 1) if latencies else None,
        "latency_ms_max": max(latencies) if latencies else None,
    }


def public(report: dict[str, Any]) -> dict[str, Any]:
    """The report without the working fields (their names start with _)."""

    return {
        **report,
        "assumptions": [
            {key: value for key, value in item.items() if not key.startswith("_")}
            for item in report["assumptions"]
        ],
    }


def run_baseline(
    *,
    db: Session,
    provider_factory: Callable[[], LLMProvider],
    oracle_path: Path,
    out: Path,
    execute: bool,
    limit: int | None = None,
    runs: int = RUNS_PER_ASSUMPTION,
    trace_dir: Path = TRACE_DIR,
    progress: Callable[[str], None] = print,
    timer: Callable[[], float] = time.perf_counter,
) -> dict[str, Any] | None:
    """Check the settings, then make the calls when execute is set.

    Returns the report, or None for a check without calls.
    """

    oracle = load_oracle(oracle_path)
    try:
        job = load_job(db, oracle.settings.thesis_id, oracle.settings.assumption_ids)
    except OracleRefusedError as error:
        raise BaselineRefusedError(str(error)) from None

    # Built for the check: it reads the environment and calls nothing.
    provider = provider_factory()
    model = getattr(provider, "model", None) or type(provider).__name__
    thinking_budget = getattr(provider, "thinking_budget", None)
    changed = setting_differences(
        oracle.settings,
        {
            "database": db.get_bind().url.database,
            "model": model,
            "thinking_budget": thinking_budget,
            "signal_pool_fingerprint": job.signal_pool_fingerprint,
        },
    )
    if changed:
        raise BaselineRefusedError(
            f"Settings differ from the oracle {repo_path(oracle.path)}: "
            + "; ".join(changed)
        )
    check_oracle_complete(oracle, job)

    prompt_version_id = selection_prompt_version_id(db)
    listing = listing_of(job.signals)
    pool_order = [signal.id for signal in job.signals]
    pool = set(pool_order)
    plan = plan_calls(oracle.settings.assumption_ids, runs)
    batch = plan[:limit] if limit is not None else plan

    progress(f"Oracle: {repo_path(oracle.path)}")
    progress(
        f"{len(job.signals)} pooled signals; listing {len(listing)} chars; "
        f"prompt version {prompt_version_id if prompt_version_id else 'not recorded'}."
    )
    for assumption in job.assumptions:
        counts = {
            direction: len(oracle.directed[assumption.id][direction])
            for direction in DIRECTIONS
        }
        prompt = build_select_candidates_prompt(
            thesis_title=job.thesis.title,
            assumption=build_assumption_context(assumption),
            signal_listing=listing,
        )
        progress(
            f"assumption {assumption.id}: D = {sum(counts.values())} "
            f"(support {counts['support']}, weaken {counts['weaken']}); "
            f"prompt {len(prompt)} chars"
        )

    if not execute:
        progress(f"Check only, no model called. --execute makes {len(batch)} calls.")
        return None

    if prompt_version_id is None:
        raise BaselineRefusedError(
            f"The selection prompt is not recorded as a {PROMPT_TASK_TYPE} prompt "
            "version, so a run could not say which prompt it used. Record it: "
            "python -m backend.scripts.register_prompt_version --all"
        )
    if out.exists():
        raise BaselineRefusedError(
            f"{repo_path(out)} exists; a report is never overwritten."
        )

    trace_path = trace_folder(oracle.settings.database, trace_dir) / f"{out.stem}.jsonl"
    trace = RunTrace(trace_path, trace_id=out.stem)
    trace.record("baseline_batch", calls=len(batch), runs_per_assumption=runs)

    assumptions = {assumption.id: assumption for assumption in job.assumptions}
    report: dict[str, Any] = {
        "kind": "long_context_baseline",
        "created_at": utc_now(),
        "registration": REGISTRATION,
        "oracle_file": repo_path(oracle.path),
        "trace_file": repo_path(trace_path),
        "settings": {
            **{
                name: oracle.settings.as_json()[name]
                for name in ("database", "thesis_id", "assumption_ids")
            },
            "model": model,
            "thinking_budget": thinking_budget,
            "signal_pool_fingerprint": list(job.signal_pool_fingerprint),
            "prompt_task_type": PROMPT_TASK_TYPE,
            "prompt_version_id": prompt_version_id,
            "runs_per_assumption": runs,
        },
        "listing_chars": len(listing),
        "calls_planned": len(batch),
        "assumptions": [
            {
                "assumption_id": assumption_id,
                "oracle": held(
                    oracle.judged[assumption_id], oracle.directed[assumption_id]
                ),
                "runs": [],
                "_directed": oracle.directed[assumption_id],
            }
            for assumption_id in oracle.settings.assumption_ids
        ],
    }
    by_assumption = {item["assumption_id"]: item for item in report["assumptions"]}

    for assumption_id, run in batch:
        directed = oracle.directed[assumption_id]
        started = timer()
        error_type = None
        try:
            selection = trace.llm_call(
                task=TASK,
                provider=provider,
                prompt_version_id=prompt_version_id,
                call=partial(
                    select_candidates,
                    thesis=job.thesis,
                    assumption=assumptions[assumption_id],
                    listing=listing,
                    provider=provider,
                ),
            )
        except Exception as error:  # noqa: BLE001 - recorded, then the rest continue
            # The trace keeps the message; the report keeps ids and counts only.
            error_type = type(error).__name__
            selection = None
        latency_ms = round((timer() - started) * 1000, 1)
        usage = dict(provider.last_usage or {})

        entry: dict[str, Any] = {
            "run": run,
            "ok": selection is not None,
            "error_type": error_type,
            "stop_reason": getattr(provider, "last_stop_reason", None),
            "usage": {key: usage.get(key) for key in USAGE_KEYS},
            "latency_ms": latency_ms,
            "est_cost_usd": estimate_cost_usd(model, usage or None),
        }
        if selection is not None:
            clean = clean_selection(selection.signal_ids, pool)
            entry.update(
                {
                    "selected_ids": clean.selected,
                    "selected": len(clean.selected),
                    "returned": clean.returned,
                    "duplicates": clean.duplicates,
                    "outside_pool_ids": clean.outside_pool,
                    "outside_pool": len(clean.outside_pool),
                    "held": held(clean.selected, directed),
                    "held_by_listing_part": held_by_listing_part(
                        clean.selected, directed, pool_order
                    ),
                }
            )
        by_assumption[assumption_id]["runs"].append(entry)

        summarize(report)
        write_report(out, public(report))
        progress(describe_call(assumption_id, entry, report))

    summarize(report)
    report = public(report)
    write_report(out, report)

    progress(f"Report: {repo_path(out)}")
    for item in report["assumptions"]:
        if item["runs"]:
            progress(describe_overlap(item))
    totals = report["totals"]
    progress(
        f"{totals['calls']} calls, {totals['failed']} failed; "
        f"est {money(totals['est_cost_usd'])}; p50 {totals['latency_ms_p50']} ms."
    )
    return report


def describe_call(assumption_id: int, entry: dict[str, Any], report: dict) -> str:
    head = f"assumption {assumption_id} run {entry['run']}: "
    if not entry["ok"]:
        return head + f"failed ({entry['error_type']}); see the trace."

    item = next(i for i in report["assumptions"] if i["assumption_id"] == assumption_id)
    oracle = item["oracle"]
    kept = entry["held"]
    return head + (
        f"selected {entry['selected']} (returned {entry['returned']}, "
        f"{entry['outside_pool']} outside the pool, {entry['duplicates']} repeated); "
        f"holds {kept['directed']} of {oracle['directed']} in D "
        f"(support {kept['support']}/{oracle['support']}, "
        f"weaken {kept['weaken']}/{oracle['weaken']}); "
        f"{entry['latency_ms'] / 1000:.1f} s, est {money(entry['est_cost_usd'])}"
    )


def money(cost: float | None) -> str:
    return "unknown" if cost is None else f"${cost:.4f}"


def describe_overlap(item: dict[str, Any]) -> str:
    agreed = item["overlap"]
    return (
        f"assumption {item['assumption_id']}: runs {agreed['runs_compared']}, "
        f"Jaccard {agreed['pairwise_jaccard']}, "
        f"{agreed['in_all_runs']} selected by all, {agreed['in_any_run']} by any"
    )


def default_out(directory: Path, now: datetime) -> Path:
    return directory / f"long-context-{now:%Y-%m-%dT%H%M%SZ}.json"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Let the model select candidates from the whole signal pool."
    )
    parser.add_argument("--oracle", type=Path, help="The oracle snapshot to compare.")
    parser.add_argument("--out", type=Path, help="Report file; never overwritten.")
    parser.add_argument("--trace-dir", type=Path, default=TRACE_DIR)
    parser.add_argument(
        "--execute", action="store_true", help="Call the model (billed)."
    )
    parser.add_argument("--limit", type=int, help="Make at most this many calls.")
    args = parser.parse_args(argv)

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1.")

    try:
        oracle_path = args.oracle or find_oracle(EVAL_DIR)
        out = args.out or default_out(oracle_path.parent, datetime.now(UTC))
        with SessionLocal() as db:
            report = run_baseline(
                db=db,
                provider_factory=build_llm_provider,
                oracle_path=oracle_path,
                out=out,
                execute=args.execute,
                limit=args.limit,
                trace_dir=args.trace_dir,
            )
    except BaselineRefusedError as error:
        raise SystemExit(f"Refused: {error}") from None

    if report is not None and report["totals"]["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
