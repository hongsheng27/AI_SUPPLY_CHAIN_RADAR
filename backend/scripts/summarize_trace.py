"""Summarize run traces: latency, tokens, cache use and estimated cost per task.

    python -m backend.scripts.summarize_trace --run 42
    python -m backend.scripts.summarize_trace outputs/traces/run-42.jsonl --json

A run maps one thesis, so a trace's cost is that thesis's cost. Costs are
estimates from backend/app/ai/pricing.py; calls on a model without a recorded
price are counted apart instead of being priced at zero.
"""

import argparse
import json
import math
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from backend.app.services.run_trace import (
    PAIR_OUTCOMES,
    USAGE_KEYS,
    trace_path,
)


def read_events(path: Path) -> list[dict[str, Any]]:
    """Every line of a trace file. A line that is not JSON is an error that
    names it, since a summary that skipped it would undercount."""

    events: list[dict[str, Any]] = []

    with path.open(encoding="utf-8") as file:
        for number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{number} is not JSON: {error}") from error

    return events


def percentile(values: Iterable[float], p: float) -> float | None:
    """Nearest rank: the smallest value at or above p percent of the values.

    Always one of the values themselves, and defined for a single call, where
    interpolation would invent a latency nobody saw.
    """

    ordered = sorted(values)
    if not ordered:
        return None

    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[rank - 1]


def summarize(events: Iterable[dict[str, Any]]) -> dict[str, Any]:
    calls_by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    cost_by_trace: dict[str, float] = defaultdict(float)
    pairs: Counter[str] = Counter({outcome: 0 for outcome in PAIR_OUTCOMES})

    for event in events:
        if event.get("event") == "llm_call":
            calls_by_task[event["task"]].append(event)
            cost_by_trace[str(event["trace_id"])] += event.get("est_cost_usd") or 0.0
        elif event.get("event") == "pair":
            pairs[event["outcome"]] += 1

    tasks = {task: summarize_calls(calls) for task, calls in calls_by_task.items()}

    return {
        "tasks": tasks,
        "est_cost_usd": sum(summary["est_cost_usd"] for summary in tasks.values()),
        "unpriced_calls": sum(summary["unpriced_calls"] for summary in tasks.values()),
        "est_cost_usd_by_trace": dict(cost_by_trace),
        "pairs": dict(pairs),
    }


def summarize_calls(calls: list[dict[str, Any]]) -> dict[str, Any]:
    latencies = [call["latency_ms"] for call in calls]
    tokens = {key: sum(call.get(key) or 0 for call in calls) for key in USAGE_KEYS}

    # The share of input read from the cache; output does not count.
    input_total = (
        tokens["input_tokens"]
        + tokens["cache_creation_input_tokens"]
        + tokens["cache_read_input_tokens"]
    )

    return {
        "calls": len(calls),
        "failed": sum(1 for call in calls if not call.get("ok")),
        "latency_ms_p50": percentile(latencies, 50),
        "latency_ms_p95": percentile(latencies, 95),
        **tokens,
        "cache_read_ratio": (
            tokens["cache_read_input_tokens"] / input_total if input_total else None
        ),
        "est_cost_usd": sum(call.get("est_cost_usd") or 0.0 for call in calls),
        "unpriced_calls": sum(1 for call in calls if call.get("est_cost_usd") is None),
    }


def format_summary(summary: dict[str, Any]) -> str:
    lines = []

    for task, numbers in sorted(summary["tasks"].items()):
        ratio = numbers["cache_read_ratio"]
        lines.append(
            f"{task}: {numbers['calls']} calls, {numbers['failed']} failed, "
            f"p50 {numbers['latency_ms_p50']:.0f} ms, "
            f"p95 {numbers['latency_ms_p95']:.0f} ms, "
            f"{numbers['input_tokens']} in / {numbers['output_tokens']} out tokens, "
            f"cache read {'n/a' if ratio is None else f'{ratio:.0%}'}, "
            f"est ${numbers['est_cost_usd']:.4f}"
        )

    lines.append(
        f"total: est ${summary['est_cost_usd']:.4f}"
        + (
            f" ({summary['unpriced_calls']} calls on a model with no recorded price)"
            if summary["unpriced_calls"]
            else ""
        )
    )
    pairs = summary["pairs"]
    lines.append(
        "pairs: "
        + ", ".join(f"{outcome} {pairs[outcome]}" for outcome in PAIR_OUTCOMES)
    )

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="*", type=Path, help="Trace files.")
    parser.add_argument("--run", type=int, action="append", default=[])
    parser.add_argument("--json", action="store_true", help="Print JSON.")
    args = parser.parse_args(argv)

    paths = [*args.paths, *(trace_path(run_id) for run_id in args.run)]
    if not paths:
        parser.error("give a trace file or --run")

    events = [event for path in paths for event in read_events(path)]
    summary = summarize(events)

    print(json.dumps(summary, indent=2) if args.json else format_summary(summary))


if __name__ == "__main__":
    main()
