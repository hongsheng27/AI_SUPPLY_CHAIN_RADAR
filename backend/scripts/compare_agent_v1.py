"""Measure the agent against the oracle (week-10.md §2.10 stage three, 10.30).

10.23 rebuilt retrieval_v1's candidates for the three evaluation assumptions and
measured them against the oracle (10.22). This script runs round two on top. For
each evaluation assumption it takes round one as the product would have left
it, lets the product's trigger table decide whether an agent looks and for
what, runs the agent with the product's prompt, tools and budget, and measures
what the agent found against the same oracle.

The oracle judged every pooled signal for these assumptions, so the agent's
accepted nominations need no judge call here: the oracle already holds the
judge's word on each of them. The agent's gain is the directed pairs (support
or weaken in the oracle) it adds outside round one's candidates.

Round one comes from the files, not the database: thesis 2 has no ThesisImpact,
because the oracle writes none. Its judgments are the oracle's labels on
retrieval_v1's candidates, and those candidates are what the agent's tools
treat as already judged (judged_ids).

Before anything runs, the settings are read again and compared (重跑指紋): the
database, thesis, assumptions, model, reasoning budget, judge prompt and signal
pool must match what the oracle and 10.23 recorded, or the comparison would not
hold. The chunk fingerprint, which the agent's passage search reads, and the
agent template's digest are recorded beside them.

It writes nothing to the database. Results go to a file under outputs/eval
(git-ignored: the agent's whys can quote corpus text) and the agent's turns to
a trace under outputs/traces. The printed report holds only ids and counts.
Without --execute it calls no model and no embedding service.

    python -m backend.scripts.compare_agent_v1                   # check, no calls
    python -m backend.scripts.compare_agent_v1 --execute --runs 1 --only 7
    python -m backend.scripts.compare_agent_v1 --execute --runs 3
"""

import argparse
import hashlib
import itertools
import json
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.ai.pricing import estimate_cost_usd
from backend.app.ai.prompts.thesis_agent import (
    THESIS_AGENT_PROMPT_TEMPLATE,
    render_agent_prompt,
)
from backend.app.ai.providers.base import LLMProvider
from backend.app.core.database import ROOT_DIR
from backend.app.models import (
    ExtractedSignal,
    InvestmentThesis,
    SupplyChainNode,
    ThesisAssumption,
)
from backend.app.rag.lexical_index import corpus_fingerprint
from backend.app.services.common.run_trace import TRACE_DIR, RunTrace, trace_folder
from backend.app.services.theses.agent_runtime import (
    AgentBudget,
    AgentOutcome,
    AgentTask,
)
from backend.app.services.theses.agent_runtime import run_agent as run_agent_loop
from backend.app.services.theses.agent_stage import (
    AGENT_STRATEGY,
    EITHER,
    EVIDENCE_SHOWN,
    SUPPORT,
    TRIGGERING_IMPORTANCE,
    WEAKEN,
    AgentSettings,
    Assignment,
    agent_assignment,
    agent_prompt_version_id,
    first_round_diagnostics,
)
from backend.app.services.theses.agent_tools import (
    SUMMARY_CHARS,
    CheckedSubmission,
    PassageSearch,
    ThesisAgentTools,
    clip,
)
from backend.app.services.theses.candidate_generation import (
    RETRIEVAL_V1,
    load_signal_pool,
)
from backend.app.services.theses.evidence_mapping_service import (
    judge_prompt_version_id,
    name_of,
    repo_path,
)
from backend.app.services.theses.evidence_state import derive_assumption_evidence_state
from backend.app.services.theses.run_ledger import StrategyPlan

EVAL_DIR = ROOT_DIR / "outputs" / "eval"
DEFAULT_ORACLE = EVAL_DIR / "oracle-2026-12-14.jsonl"
DEFAULT_RETRIEVAL = EVAL_DIR / "oracle-2026-12-14-retrieval_v1.json"

DIRECTED = (str(SUPPORT), str(WEAKEN))
# The settings the oracle recorded (build_oracle's OracleSettings), which the
# live ones must equal.
SETTING_KEYS = (
    "database",
    "thesis_id",
    "assumption_ids",
    "model",
    "thinking_budget",
    "prompt_version_id",
    "signal_pool_fingerprint",
)
DEFAULT_RUNS = 3
MAX_RUNS = 10


class CompareRefusedError(Exception):
    """The files or the database do not allow a valid comparison."""


# --- the files --------------------------------------------------------------------


@dataclass(frozen=True)
class Oracle:
    settings: dict[str, Any]
    # (assumption_id, signal_id) -> impact, for every pair the header promised.
    labels: dict[tuple[int, int], str]


def read_oracle(path: Path) -> Oracle:
    """The oracle's labels, read as build_oracle reads its own file, and
    refused unless it is whole.

    An oracle with holes would count a pair the agent found as no gain, so a
    pair that only failed, or a header whose pair count does not match, stops
    the comparison. A last line without a newline is a write that did not
    finish and is left out.
    """

    if not path.exists():
        raise CompareRefusedError(f"No oracle at {path}.")

    lines = path.read_text(encoding="utf-8").split("\n")[:-1]
    header: dict[str, Any] | None = None
    labels: dict[tuple[int, int], str] = {}
    failed: set[tuple[int, int]] = set()

    for number, line in enumerate(lines, start=1):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            raise CompareRefusedError(f"{path} line {number} is not JSON.") from None

        kind = record.get("kind")
        if number == 1:
            if kind != "header":
                raise CompareRefusedError(f"{path} does not start with a header.")
            header = record
            continue

        pair = (record["assumption_id"], record["signal_id"])
        if kind == "judgment":
            labels[pair] = record["impact"]
            failed.discard(pair)
        elif kind == "failure":
            if pair not in labels:
                failed.add(pair)
        else:
            raise CompareRefusedError(f"{path} line {number} has kind {kind!r}.")

    if header is None:
        raise CompareRefusedError(f"{path} is empty.")
    if failed or len(labels) != header["pairs"]:
        raise CompareRefusedError(
            f"{path} holds {len(labels)} of {header['pairs']} judgments "
            f"({len(failed)} only failed); finish it with build_oracle first."
        )

    return Oracle(settings=header["settings"], labels=labels)


@dataclass(frozen=True)
class RoundOnePlan:
    """retrieval_v1's plan for one assumption, as 10.23 rebuilt it."""

    candidate_ids: tuple[int, ...]
    dropped: tuple[int, ...]
    # In the product's order: company, node, node_1hop, semantic.
    channel_counts: dict[str, int]


def read_round_one(
    path: Path, oracle_path: Path, oracle: Oracle
) -> dict[int, RoundOnePlan]:
    """10.23's candidates, refused unless they were built against this
    oracle with the same settings."""

    if not path.exists():
        raise CompareRefusedError(f"No retrieval_v1 comparison at {path}.")

    data = json.loads(path.read_text(encoding="utf-8"))
    if data["strategy"] != RETRIEVAL_V1:
        raise CompareRefusedError(f"{path} measured {data['strategy']!r}.")
    if Path(data["oracle"]).name != oracle_path.name:
        raise CompareRefusedError(
            f"{path} was measured against {data['oracle']}, not {oracle_path.name}."
        )
    if data["settings"] != oracle.settings:
        raise CompareRefusedError(
            f"{path} was built with other settings than {oracle_path.name}."
        )

    return {
        int(key): RoundOnePlan(
            candidate_ids=tuple(item["candidate_ids"]),
            dropped=tuple(item["dropped"]),
            channel_counts={
                channel: counts["found"] for channel, counts in item["channels"].items()
            },
        )
        for key, item in data["assumptions"].items()
    }


# --- the live settings (重跑指紋) -----------------------------------------------------


def live_settings(
    db: Session, provider: LLMProvider, settings: dict[str, Any]
) -> dict[str, Any]:
    """The oracle's fields, read now. thesis_id and assumption_ids are read
    back from the database, so a missing thesis or assumption, or one moved
    to another thesis, shows as a difference."""

    thesis = db.get(InvestmentThesis, settings["thesis_id"])
    assumptions = [
        db.get(ThesisAssumption, assumption_id)
        for assumption_id in settings["assumption_ids"]
    ]

    return {
        "database": db.get_bind().url.database,
        "thesis_id": thesis.id if thesis is not None else None,
        "assumption_ids": [
            assumption.id
            for assumption in assumptions
            if assumption is not None and assumption.thesis_id == settings["thesis_id"]
        ],
        "model": name_of(provider),
        "thinking_budget": getattr(provider, "thinking_budget", None),
        "prompt_version_id": judge_prompt_version_id(db),
        "signal_pool_fingerprint": list(load_signal_pool(db).fingerprint),
    }


def differences(expected: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    return [
        f"{key}: {expected[key]!r} in the oracle, {actual[key]!r} now"
        for key in SETTING_KEYS
        if expected[key] != actual[key]
    ]


def template_digest() -> str:
    return hashlib.sha256(THESIS_AGENT_PROMPT_TEMPLATE.encode()).hexdigest()


# --- round one, and what the agent is told ----------------------------------------


@dataclass(frozen=True)
class RoundOne:
    state: str
    support: int
    weaken: int
    assignment: Assignment | None


def round_one(
    labels: dict[tuple[int, int], str],
    assumption: ThesisAssumption,
    judged_ids: Sequence[int],
    mixed_k: int,
) -> RoundOne:
    """The state and the trigger after judging judged_ids, as plan_agents
    would find them had the judge ruled on each pair as the oracle did."""

    impacts = [labels[(assumption.id, signal_id)] for signal_id in judged_ids]
    state = derive_assumption_evidence_state(
        [SimpleNamespace(impact=impact) for impact in impacts]
    ).value
    support = impacts.count(SUPPORT)
    weaken = impacts.count(WEAKEN)

    return RoundOne(
        state=state,
        support=support,
        weaken=weaken,
        assignment=agent_assignment(
            state=state,
            importance=assumption.importance,
            support=support,
            weaken=weaken,
            mixed_k=mixed_k,
        ),
    )


def trigger_row(result: RoundOne) -> tuple[str, str | None, str | None]:
    """The trigger table's row: the state, and what an agent is sent for."""

    assignment = result.assignment
    return (
        result.state,
        assignment.mode if assignment else None,
        str(assignment.look_for) if assignment else None,
    )


def evidence_lines(
    rows: Sequence[tuple[str, int, str | None]], look_for: str
) -> tuple[str, str]:
    """(count, lines) for the first message from (impact, signal id, summary)
    rows in judging order, as agent_stage's directional_evidence writes them.
    A test holds the two to the same text."""

    countered = {WEAKEN: SUPPORT, SUPPORT: WEAKEN}.get(look_for)
    ordered = sorted(rows, key=lambda row: row[0] != countered)
    shown = ordered[:EVIDENCE_SHOWN]

    lines = "\n".join(
        f"- {impact}, signal {signal_id}: {clip(summary, SUMMARY_CHARS)}"
        for impact, signal_id, summary in shown
    )
    return f"{len(shown)} of {len(rows)}", lines or "(none)"


def build_agent_task(
    db: Session,
    *,
    assumption: ThesisAssumption,
    assignment: Assignment,
    labels: dict[tuple[int, int], str],
    plan: RoundOnePlan,
    budget: AgentBudget,
    prompt_version_id: int | None,
) -> AgentTask:
    """The agent's prompt, filled with the values build_task fills in the
    product. Round one's directed judgments go in the order the candidates
    would have been judged."""

    summaries = dict(
        db.execute(
            select(ExtractedSignal.id, ExtractedSignal.summary).where(
                ExtractedSignal.id.in_(plan.candidate_ids)
            )
        ).all()
    )
    rows = [
        (labels[(assumption.id, signal_id)], signal_id, summaries.get(signal_id))
        for signal_id in plan.candidate_ids
        if labels[(assumption.id, signal_id)] in DIRECTED
    ]
    look_for = str(assignment.look_for)
    evidence_count, evidence = evidence_lines(rows, look_for)
    node = (
        db.get(SupplyChainNode, assumption.related_node_id)
        if assumption.related_node_id is not None
        else None
    )
    diagnostics = first_round_diagnostics(
        {
            RETRIEVAL_V1: StrategyPlan(
                channel_counts=plan.channel_counts,
                candidate_ids=list(plan.candidate_ids),
                dropped=list(plan.dropped),
                # Counts a run keeps; the diagnostics do not read them.
                judged=0,
                skipped_existing=0,
                failed=0,
            )
        }
    )
    system, opening = render_agent_prompt(
        {
            "assumption": assumption.description,
            "importance": assumption.importance,
            "node": node.name if node is not None else "none",
            "mode": assignment.mode,
            "look_for": look_for,
            "max_turns": str(budget.max_turns),
            "max_tool_calls": str(budget.max_tool_calls),
            "evidence_count": evidence_count,
            "evidence": evidence,
            "diagnostics": diagnostics,
        }
    )
    return AgentTask(
        assumption_id=assumption.id,
        mode=assignment.mode,
        system=system,
        opening=opening,
        prompt_version_id=prompt_version_id,
    )


# --- one agent, measured ----------------------------------------------------------


def measure(
    outcome: AgentOutcome,
    *,
    assumption: ThesisAssumption,
    labels: dict[tuple[int, int], str],
    first: RoundOne,
    candidate_ids: Sequence[int],
    look_for: str,
    model: str,
    mixed_k: int,
) -> dict[str, Any]:
    """One run's record: what the agent did, and what the oracle says of what
    it handed in.

    directed_gain counts accepted nominations the oracle calls support or
    weaken; sought_gain those on the side the agent was sent for. Accepted ids
    are never round one's candidates (judged_ids), so every one is new.
    trigger_changed says whether round one plus the accepted nominations,
    judged as the oracle did, falls in another row of the trigger table.
    """

    submission = outcome.submission
    if not isinstance(submission, CheckedSubmission):
        submission = None
    accepted = list(submission.accepted_ids) if submission else []
    impacts = {signal_id: labels[(assumption.id, signal_id)] for signal_id in accepted}
    directed = [signal_id for signal_id in accepted if impacts[signal_id] in DIRECTED]
    sought = [
        signal_id
        for signal_id in directed
        if look_for == EITHER or impacts[signal_id] == look_for
    ]
    after = round_one(labels, assumption, [*candidate_ids, *accepted], mixed_k)

    return {
        "stop_reason": outcome.stop_reason,
        "exhausted": outcome.exhausted,
        # The budget that gave the run a submit-only last turn, if one did.
        "closing": outcome.closing,
        "error": outcome.error,
        "turns": outcome.turns,
        "tool_calls": outcome.tool_calls,
        "tool_errors": outcome.tool_errors,
        "usage": outcome.usage,
        "cost_usd": estimate_cost_usd(model, outcome.usage),
        "outcome": submission.outcome if submission else None,
        "nominated_ids": list(submission.nominated_ids) if submission else [],
        "accepted_ids": accepted,
        "accepted_impacts": {str(key): value for key, value in impacts.items()},
        "rejected": [
            {"signal_id": dropped.id, "reason": dropped.reason}
            for dropped in (submission.dropped if submission else ())
        ],
        "directed_gain_ids": directed,
        "directed_gain": len(directed),
        "sought_gain_ids": sought,
        "sought_gain": len(sought),
        "precision": len(directed) / len(accepted) if accepted else None,
        # Each accepted nomination is one more judge call in the product.
        "judge_calls_needed": len(accepted),
        "state_after": after.state,
        "trigger_changed": trigger_row(after) != trigger_row(first),
        "passages_without_signal": (
            list(submission.passages_without_signal) if submission else []
        ),
        "whys": (
            {str(key): why for key, why in submission.whys.items()}
            if submission
            else {}
        ),
        "searched": submission.searched if submission else "",
    }


def jaccard(first: Sequence[int], second: Sequence[int]) -> float | None:
    union = set(first) | set(second)
    return len(set(first) & set(second)) / len(union) if union else None


def summarize(runs: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Across one assumption's runs: the union of what they found, how much
    the runs agree, and what each pair found cost."""

    gained = sorted(
        {signal_id for run in runs for signal_id in run["directed_gain_ids"]}
    )
    costs = [run["cost_usd"] for run in runs]
    cost = sum(costs) if runs and None not in costs else None
    found = sum(run["directed_gain"] for run in runs)
    overlaps = [
        value
        for first, second in itertools.combinations(runs, 2)
        if (value := jaccard(first["accepted_ids"], second["accepted_ids"])) is not None
    ]

    return {
        "runs": len(runs),
        "stop_reasons": dict(Counter(run["stop_reason"] for run in runs)),
        "closing": dict(Counter(run["closing"] for run in runs if run["closing"])),
        "directed_gain_union": len(gained),
        "directed_gain_union_ids": gained,
        "mean_directed_gain": found / len(runs) if runs else None,
        "mean_jaccard": sum(overlaps) / len(overlaps) if overlaps else None,
        "cost_usd": cost,
        # The agent's own calls; the judge calls are counted apart.
        "cost_per_directed_pair": cost / found if cost is not None and found else None,
        "judge_calls_needed": sum(run["judge_calls_needed"] for run in runs),
        "trigger_changed_runs": sum(run["trigger_changed"] for run in runs),
    }


# --- the comparison ---------------------------------------------------------------


@dataclass
class Comparison:
    db: Session
    provider: LLMProvider
    oracle: Oracle
    plans: dict[int, RoundOnePlan]
    settings: AgentSettings
    assumption_ids: tuple[int, ...]

    def check(self) -> dict[str, Any]:
        """The live settings, refused if any differs from the oracle's, if
        10.23 has no plan for an assumption, or if the oracle lacks a label
        for a pooled signal (the agent can nominate any of them)."""

        live = live_settings(self.db, self.provider, self.oracle.settings)
        found = differences(self.oracle.settings, live)
        if found:
            raise CompareRefusedError(
                "Settings differ from the oracle's: " + "; ".join(found)
            )

        unknown = sorted(set(self.assumption_ids) - set(self.plans))
        if unknown:
            raise CompareRefusedError(f"10.23 has no candidates for {unknown}.")

        pool = [signal.id for signal in load_signal_pool(self.db).signals]
        for assumption_id in self.assumption_ids:
            unlabelled = [
                signal_id
                for signal_id in pool
                if (assumption_id, signal_id) not in self.oracle.labels
            ]
            if unlabelled:
                raise CompareRefusedError(
                    f"The oracle has no label for {len(unlabelled)} pooled "
                    f"signals of assumption {assumption_id}."
                )
        return live

    def first_rounds(self) -> dict[int, RoundOne]:
        return {
            assumption_id: round_one(
                self.oracle.labels,
                self.db.get(ThesisAssumption, assumption_id),
                self.plans[assumption_id].candidate_ids,
                mixed_k=self.settings.mixed_k,
            )
            for assumption_id in self.assumption_ids
        }

    def run(
        self,
        *,
        runs: int,
        search: PassageSearch,
        trace: RunTrace,
        clock: Callable[[], float] = time.monotonic,
    ) -> dict[str, Any]:
        """Each triggered assumption's agent, runs times, one after another.
        Only reads: the tools read, and nothing here writes."""

        results: dict[str, Any] = {}
        budget = self.settings.budget
        model = name_of(self.provider)
        prompt_version_id = agent_prompt_version_id(self.db)

        for assumption_id, first in self.first_rounds().items():
            assumption = self.db.get(ThesisAssumption, assumption_id)
            plan = self.plans[assumption_id]
            entry: dict[str, Any] = {
                "round_one": round_one_record(first, plan, self.oracle, assumption_id),
                "runs": [],
            }
            results[str(assumption_id)] = entry

            # The reasons plan_agents gives.
            assignment = first.assignment
            if assignment is None:
                entry["skipped"] = (
                    "no_trigger"
                    if assumption.importance in TRIGGERING_IMPORTANCE
                    else "low_importance"
                )
                continue
            if assignment.mode not in self.settings.modes:
                entry["skipped"] = "mode_off"
                continue

            task = build_agent_task(
                self.db,
                assumption=assumption,
                assignment=assignment,
                labels=self.oracle.labels,
                plan=plan,
                budget=budget,
                prompt_version_id=prompt_version_id,
            )
            for number in range(1, runs + 1):
                span = trace.record(
                    "agent_run",
                    assumption_id=assumption_id,
                    run=number,
                    mode=assignment.mode,
                    look_for=str(assignment.look_for),
                )
                tools = ThesisAgentTools(
                    self.db,
                    thesis_id=assumption.thesis_id,
                    assumption_id=assumption_id,
                    search=search,
                    max_nominations=budget.max_nominations,
                    judged_ids=plan.candidate_ids,
                )
                outcome = run_agent_loop(
                    task,
                    self.provider,
                    tools,
                    trace,
                    budget=budget,
                    parent_span_id=span,
                    clock=clock,
                )
                entry["runs"].append(
                    measure(
                        outcome,
                        assumption=assumption,
                        labels=self.oracle.labels,
                        first=first,
                        candidate_ids=plan.candidate_ids,
                        look_for=str(assignment.look_for),
                        model=model,
                        mixed_k=self.settings.mixed_k,
                    )
                )
            entry["summary"] = summarize(entry["runs"])

        return results


def round_one_record(
    first: RoundOne, plan: RoundOnePlan, oracle: Oracle, assumption_id: int
) -> dict[str, Any]:
    """Round one in numbers, and what it left for an agent to find."""

    held = set(plan.candidate_ids)
    directed = {
        signal_id: impact
        for (labelled, signal_id), impact in oracle.labels.items()
        if labelled == assumption_id and impact in DIRECTED
    }
    missed = [signal_id for signal_id in directed if signal_id not in held]
    _, mode, look_for = trigger_row(first)

    return {
        "state": first.state,
        "support": first.support,
        "weaken": first.weaken,
        "mode": mode,
        "look_for": look_for,
        "candidates": len(plan.candidate_ids),
        "directed_in_oracle": len(directed),
        "held": len(directed) - len(missed),
        "missed_directed": len(missed),
        "missed_weaken": sum(directed[signal_id] == WEAKEN for signal_id in missed),
        "missed_support": sum(directed[signal_id] == SUPPORT for signal_id in missed),
    }


# --- the report -------------------------------------------------------------------


def number(value: float | None, pattern: str) -> str:
    return pattern.format(value) if value is not None else "-"


def plan_lines(results: dict[int, RoundOne], live: dict[str, Any]) -> list[str]:
    """What --execute would run, read from the files and the database alone."""

    lines = [
        (
            f"settings match the oracle's: {live['database']}, "
            f"thesis {live['thesis_id']}, pool {live['signal_pool_fingerprint']}, "
            f"judge prompt {live['prompt_version_id']}, model {live['model']}"
        )
    ]
    for assumption_id, first in results.items():
        _, mode, look_for = trigger_row(first)
        lines.append(
            f"assumption {assumption_id}: round one {first.state} "
            f"(support {first.support}, weaken {first.weaken}) -> "
            + (f"{mode}, look for {look_for}" if mode else "no agent")
        )
    return lines


def report_lines(results: dict[str, Any]) -> list[str]:
    """Ids and counts only: no summary, why or searched text."""

    lines: list[str] = []
    for assumption_id, entry in results.items():
        first = entry["round_one"]
        lines.append(
            f"assumption {assumption_id}: round one {first['state']} "
            f"(support {first['support']}, weaken {first['weaken']}); "
            f"held {first['held']} of {first['directed_in_oracle']} directed, "
            f"missed {first['missed_directed']} ({first['missed_weaken']} weaken)"
        )
        if "skipped" in entry:
            lines.append(f"  no agent: {entry['skipped']}")
            continue
        lines.append(f"  agent: {first['mode']}, look for {first['look_for']}")
        for count, run in enumerate(entry["runs"], start=1):
            lines.append(
                f"  run {count}: {run['stop_reason']}"
                + (f" in a closing turn ({run['closing']})" if run["closing"] else "")
                + f", {run['turns']} turns, "
                f"{run['tool_calls']} tool calls; accepted {len(run['accepted_ids'])}, "
                f"directed gain {run['directed_gain']} "
                f"(sought side {run['sought_gain']}), "
                f"precision {number(run['precision'], '{:.2f}')}, "
                f"{number(run['cost_usd'], '${:.4f}')}; "
                f"trigger changed: {run['trigger_changed']}"
            )
        summary = entry["summary"]
        lines.append(
            f"  all runs: union of directed gain {summary['directed_gain_union']}, "
            f"mean Jaccard {number(summary['mean_jaccard'], '{:.2f}')}, "
            f"cost per directed pair "
            f"{number(summary['cost_per_directed_pair'], '${:.4f}')}, "
            f"stop reasons {summary['stop_reasons']}"
        )
    return lines


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--oracle", type=Path, default=DEFAULT_ORACLE)
    parser.add_argument("--retrieval", type=Path, default=DEFAULT_RETRIEVAL)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--runs", type=int, default=DEFAULT_RUNS)
    parser.add_argument(
        "--only",
        type=int,
        action="append",
        help="An evaluation assumption to run; repeat for more. Default: all three.",
    )
    parser.add_argument("--trace-dir", type=Path, default=TRACE_DIR)
    parser.add_argument(
        "--execute", action="store_true", help="Call the model and the embeddings."
    )
    args = parser.parse_args(argv)

    if not 1 <= args.runs <= MAX_RUNS:
        parser.error(f"--runs is between 1 and {MAX_RUNS}.")

    oracle = read_oracle(args.oracle)
    plans = read_round_one(args.retrieval, args.oracle, oracle)
    registered = tuple(oracle.settings["assumption_ids"])
    only = tuple(args.only) if args.only else registered
    if not set(only) <= set(registered):
        parser.error(f"--only takes the evaluation assumptions {list(registered)}.")

    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%SZ")
    out = args.out or EVAL_DIR / f"agent-v1-{stamp}.json"
    if out.exists():
        parser.error(f"{out} exists; give another --out.")

    # Imported here so the tests import this module without a provider or a
    # session factory.
    from backend.app.ai.providers.factory import build_llm_provider
    from backend.app.core.database import SessionLocal
    from backend.app.rag.embeddings import build_embedding_provider
    from backend.app.services.theses.agent_tools import hybrid_search

    with SessionLocal() as db:
        comparison = Comparison(
            db=db,
            provider=build_llm_provider(),
            oracle=oracle,
            plans=plans,
            settings=AgentSettings(),
            assumption_ids=only,
        )
        live = comparison.check()
        for line in plan_lines(comparison.first_rounds(), live):
            print(line)

        if not args.execute:
            print("No calls made. Add --execute to run the agents.")
            return

        chunks = list(corpus_fingerprint(db))
        trace_path = trace_folder(live["database"], args.trace_dir) / (
            f"agent-v1-{stamp}.jsonl"
        )
        trace = RunTrace(trace_path, trace_id=f"agent-v1-{stamp}")
        started = time.monotonic()
        results = comparison.run(
            runs=args.runs,
            search=hybrid_search(db, build_embedding_provider()),
            trace=trace,
        )
        seconds = round(time.monotonic() - started, 1)
        db.rollback()  # it only read

    record = {
        "oracle": repo_path(args.oracle),
        "retrieval": repo_path(args.retrieval),
        "settings": live,
        "chunk_fingerprint": chunks,
        "agent": {
            "strategy": AGENT_STRATEGY,
            "template_sha256": template_digest(),
            "budget": comparison.settings.params(),
            "modes": list(comparison.settings.modes),
        },
        "runs_per_assumption": args.runs,
        "seconds": seconds,
        "trace_file": repo_path(trace_path),
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "assumptions": results,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")

    for line in report_lines(results):
        print(line)
    print(f"Wrote {repo_path(out)}; trace {repo_path(trace_path)}.")


if __name__ == "__main__":
    main()
