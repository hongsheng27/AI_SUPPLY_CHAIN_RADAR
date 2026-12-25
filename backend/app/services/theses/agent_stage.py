"""Round two of a mapping run: the agent phase (week-10.md §1.4 steps 5-7, §2.8).

A run opened with the agent phase (enable_agent_phase) does not close when
round one has judged its last pair. Its states after round one, with each
assumption's importance, decide which assumptions an agent looks into
(plan_agents, by the trigger table in agent_assignment). Each later step runs
one agent (run_next_agent). Its accepted nominations go into the ledger as an
agent_v1 plan, shaped like retrieval_v1's, so the judging steps judge them
pair by pair with the same judge, and every page that reads plans reads this
one too. The run closes once no agent is queued and no pair is owed.

The agent never writes: its tools only read, and the step writes its outcome
to the ledger only after the agent has stopped. A run whose agent fails keeps
round one's result and records why it stopped.

advance_mapping_run picks each step's work, so the route has one entry point.
"""

import copy
import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.ai.prompts.thesis_agent import (
    THESIS_AGENT_PROMPT_TEMPLATE,
    render_agent_prompt,
)
from backend.app.ai.providers.base import LLMProvider
from backend.app.models import (
    ExtractedSignal,
    InvestmentThesis,
    PipelineRun,
    PromptVersion,
    SupplyChainNode,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.rag.lexical_index import corpus_fingerprint
from backend.app.schemas.source_detail import RunStatus
from backend.app.schemas.thesis import (
    AssumptionEvidenceState,
    ImpactWeight,
    ThesisImpactType,
)
from backend.app.services.common.run_trace import RunTrace
from backend.app.services.theses.agent_runtime import (
    AGENT_MODES,
    DEFAULT_BUDGET,
    AgentBudget,
    AgentOutcome,
    AgentTask,
    run_agent,
)
from backend.app.services.theses.agent_tools import (
    SUMMARY_CHARS,
    CheckedSubmission,
    PassageSearch,
    ThesisAgentTools,
    clip,
)
from backend.app.services.theses.evidence_mapping_service import (
    STEP_TIME_BUDGET_SECONDS,
    StepRefusedError,
    check_run_can_continue,
    close_run,
    close_run_as_failed,
    find_mapping_run,
    judge_next_pairs,
    pending_pairs,
    stored_path,
    thesis_assumptions,
)
from backend.app.services.theses.mapping_run_read_service import thesis_mapping_runs
from backend.app.services.theses.thesis_service import (
    counts_toward_evidence_state,
    current_impacts_by_assumption,
    derive_assumption_evidence_state,
    existing_impact_ids,
)

AGENT_STRATEGY = "agent_v1"
AGENT_TASK_TYPE = "thesis_agent"

# What the first message's "Look for" can say; the system prompt defines each.
EITHER, SUPPORT, WEAKEN = "either", ThesisImpactType.SUPPORT, ThesisImpactType.WEAKEN

# Directional evidence shown to the agent (§2.8).
EVIDENCE_SHOWN = 10

TRIGGERING_IMPORTANCE = (ImpactWeight.HIGH, ImpactWeight.MEDIUM)


@dataclass(frozen=True)
class AgentSettings:
    """What a run's agent phase is allowed to do. Recorded in the ledger when
    the run opens, so every agent in the run works under the same settings."""

    # Both, until D3 picks from the oracle's misses (week-10.md §2.8).
    modes: tuple[str, ...] = AGENT_MODES
    # Registered in 10.21 (week-10-registration.md §4, D12).
    mixed_k: int = 2
    budget: AgentBudget = DEFAULT_BUDGET

    def __post_init__(self) -> None:
        if not set(self.modes) <= set(AGENT_MODES):
            raise ValueError(f"Agent modes are among {AGENT_MODES}.")
        if self.mixed_k < 0:
            raise ValueError("mixed_k cannot be negative.")

    def params(self) -> dict[str, int]:
        """For the ledger's strategies, which the runs page reads as whole
        numbers."""

        budget = self.budget
        return {
            "max_turns": budget.max_turns,
            "max_tool_calls": budget.max_tool_calls,
            "max_input_tokens": budget.max_input_tokens,
            "wall_clock_seconds": round(budget.wall_clock_seconds),
            "max_tool_errors": budget.max_tool_errors,
            "max_nominations": budget.max_nominations,
            "mixed_k": self.mixed_k,
        }


def budget_from(params: dict[str, int]) -> AgentBudget:
    return AgentBudget(
        max_turns=params["max_turns"],
        max_tool_calls=params["max_tool_calls"],
        max_input_tokens=params["max_input_tokens"],
        wall_clock_seconds=float(params["wall_clock_seconds"]),
        max_tool_errors=params["max_tool_errors"],
        max_nominations=params["max_nominations"],
    )


@dataclass(frozen=True)
class Assignment:
    mode: str
    # either, support or weaken: the side the agent looks for.
    look_for: str


def agent_assignment(
    *,
    state: str,
    importance: str,
    support: int,
    weaken: int,
    mixed_k: int,
) -> Assignment | None:
    """The trigger table of §2.8: whether an assumption gets an agent after
    round one, and which. support and weaken count the current generation's
    judgments.

    A mixed assumption is looked into only when one side has at most mixed_k
    judgments and the sides differ (D12): a lone counter-judgment hides a
    confirmation bias as easily as none.
    """

    if importance not in TRIGGERING_IMPORTANCE:
        return None

    if state in (
        AssumptionEvidenceState.MISSING,
        AssumptionEvidenceState.INCONCLUSIVE,
    ):
        return Assignment("fill_gap", EITHER)

    if importance != ImpactWeight.HIGH:
        return None

    if state == AssumptionEvidenceState.SUPPORTED:
        return Assignment("seek_counter", WEAKEN)
    if state == AssumptionEvidenceState.CHALLENGED:
        return Assignment("seek_counter", SUPPORT)
    if (
        state == AssumptionEvidenceState.MIXED
        and support != weaken
        and min(support, weaken) <= mixed_k
    ):
        return Assignment("seek_counter", SUPPORT if support < weaken else WEAKEN)

    return None


# --- opening the phase ------------------------------------------------------------


def agent_prompt_version_id(db: Session) -> int | None:
    """The recorded version of the agent template in code, if it is recorded,
    matched on the text as the judge's is."""

    return db.scalar(
        select(PromptVersion.id)
        .where(
            PromptVersion.task_type == AGENT_TASK_TYPE,
            PromptVersion.prompt_text == THESIS_AGENT_PROMPT_TEMPLATE,
        )
        .order_by(PromptVersion.id.desc())
        .limit(1)
    )


def enable_agent_phase(db: Session, run: PipelineRun, settings: AgentSettings) -> None:
    """Give a run just opened its agent phase; flushed, not committed, like
    the opening itself.

    The chunk fingerprint is taken now, beside the signal pool's, so a later
    run can tell whether the corpus changed since this run's agents looked.
    """

    ledger = copy.deepcopy(run.run_metadata)
    ledger["strategies"][AGENT_STRATEGY] = settings.params()
    ledger["prompt_version_ids"][AGENT_TASK_TYPE] = agent_prompt_version_id(db)
    ledger["agent"] = {
        "modes": list(settings.modes),
        "chunk_fingerprint": list(corpus_fingerprint(db)),
        # Set when round one ends (plan_agents).
        "round_one_states": None,
        "queue": None,
        "skipped": {},
    }
    run.run_metadata = ledger
    db.flush()


# --- planning: after round one ------------------------------------------------------


def look_key(
    ledger: dict[str, Any],
    *,
    prompt_version_id: int | None,
    mode: str,
    look_for: str,
    description: str,
) -> dict[str, Any]:
    """Everything an agent's look into one assumption depends on (§2.5
    增量重驗): the corpus (signal pool and chunks), the prompt version, the
    model, the budget, the mode and side, and the assumption's text, kept as
    a digest. An assumption is looked into again when any of it differs from
    its last look.

    Every part is read from the ledger, or is a string, so a key an earlier
    run stored compares equal to one built now.
    """

    return {
        "signal_pool": ledger["signal_pool"]["fingerprint"],
        "chunks": ledger["agent"]["chunk_fingerprint"],
        "prompt_version_id": prompt_version_id,
        "model": ledger["model"],
        "budget": ledger["strategies"][AGENT_STRATEGY],
        "mode": mode,
        "look_for": look_for,
        "assumption": hashlib.sha256(description.encode()).hexdigest()[:16],
    }


def last_agent_looks(
    db: Session, thesis_id: int, before_run_id: int
) -> dict[int, dict[str, Any]]:
    """Each assumption's look_key from its last look: the newest earlier run
    that closed as a success and whose agent submitted for it.

    Only a submit counts as a look. An agent that ran out of budget, ended
    without submitting, hit too many tool errors or met a provider error
    handed nothing in, so the assumption is looked into again.
    """

    found: dict[int, dict[str, Any]] = {}

    for run in thesis_mapping_runs(db, thesis_id):  # newest first
        ledger = run.run_metadata
        if (
            run.id >= before_run_id
            or run.status != RunStatus.SUCCESS
            or not ledger.get("agent")
        ):
            continue
        for key, plans in ledger["assumptions"].items():
            plan = plans.get(AGENT_STRATEGY)
            if plan is not None and plan["stop_reason"] == "submitted":
                found.setdefault(int(key), plan["looked_with"])

    return found


def plan_agents(db: Session, run: PipelineRun, thesis: InvestmentThesis) -> None:
    """Decide, once, which assumptions get an agent; not committed.

    Each assumption is queued or skipped with a reason: low_importance,
    no_trigger, mode_off (its mode is not enabled), or already_looked (an
    agent submitted for it with this same look_key, §2.5 增量重驗).
    """

    ledger = copy.deepcopy(run.run_metadata)
    agent = ledger["agent"]
    mixed_k = ledger["strategies"][AGENT_STRATEGY]["mixed_k"]
    impacts = current_impacts_by_assumption(db, thesis_id=thesis.id)
    previous = last_agent_looks(db, thesis.id, run.id)
    # The version the agents will run with: recorded when the run opened, or
    # registered since then (check_agent_prompt records it at the first step).
    prompt_version_id = ledger["prompt_version_ids"][AGENT_TASK_TYPE]
    if prompt_version_id is None:
        prompt_version_id = agent_prompt_version_id(db)

    states: dict[str, str] = {}
    queue: list[dict[str, Any]] = []
    skipped: dict[str, str] = {}

    for assumption in thesis_assumptions(db, thesis.id):
        key = str(assumption.id)
        counted = impacts.get(assumption.id, [])
        states[key] = derive_assumption_evidence_state(counted).value
        assignment = agent_assignment(
            state=states[key],
            importance=assumption.importance,
            support=sum(impact.impact == SUPPORT for impact in counted),
            weaken=sum(impact.impact == WEAKEN for impact in counted),
            mixed_k=mixed_k,
        )

        if assignment is None:
            skipped[key] = (
                "no_trigger"
                if assumption.importance in TRIGGERING_IMPORTANCE
                else "low_importance"
            )
        elif assignment.mode not in agent["modes"]:
            skipped[key] = "mode_off"
        elif previous.get(assumption.id) == look_key(
            ledger,
            prompt_version_id=prompt_version_id,
            mode=assignment.mode,
            look_for=str(assignment.look_for),
            description=assumption.description,
        ):
            skipped[key] = "already_looked"
        else:
            queue.append(
                {
                    "assumption_id": assumption.id,
                    "mode": assignment.mode,
                    "look_for": str(assignment.look_for),
                }
            )

    agent.update(round_one_states=states, queue=queue, skipped=skipped)
    run.run_metadata = ledger


# --- one agent ----------------------------------------------------------------------


def directional_evidence(
    db: Session, thesis_id: int, assumption_id: int, look_for: str
) -> tuple[str, str]:
    """(count, lines) of the judgments with a direction that count now.

    The side the agent is to counter comes first: seek_counter has to read it
    before it can look the other way.
    """

    rows = db.execute(
        select(ThesisImpact.impact, ExtractedSignal.id, ExtractedSignal.summary)
        .join(ExtractedSignal, ExtractedSignal.id == ThesisImpact.signal_id)
        .where(
            ThesisImpact.thesis_id == thesis_id,
            ThesisImpact.assumption_id == assumption_id,
            ThesisImpact.impact.in_((SUPPORT, WEAKEN)),
            counts_toward_evidence_state(),
        )
        .order_by(ThesisImpact.id)
    ).all()
    countered = {WEAKEN: SUPPORT, SUPPORT: WEAKEN}.get(look_for)
    rows.sort(key=lambda row: row.impact != countered)
    shown = rows[:EVIDENCE_SHOWN]

    lines = "\n".join(
        f"- {row.impact}, signal {row.id}: {clip(row.summary, SUMMARY_CHARS)}"
        for row in shown
    )
    return f"{len(shown)} of {len(rows)}", lines or "(none)"


def first_round_diagnostics(plans: dict[str, Any]) -> str:
    """Each first-round strategy's channel counts and what its cap cut."""

    parts = [
        f"{strategy}: channels "
        + ", ".join(
            f"{channel} {count}" for channel, count in plan["channel_counts"].items()
        )
        + f"; {len(plan['candidate_ids'])} candidates kept, "
        + f"{len(plan['dropped'])} cut by the cap"
        for strategy, plan in plans.items()
        if strategy != AGENT_STRATEGY
    ]
    return "; ".join(parts) or "no first-round search"


def build_task(
    db: Session,
    *,
    thesis_id: int,
    assumption: ThesisAssumption,
    entry: dict[str, Any],
    plans: dict[str, Any],
    prompt_version_id: int | None,
    budget: AgentBudget,
) -> AgentTask:
    """The rendered prompt for one queued agent. Its limits come from the
    budget the run recorded, the one run_agent enforces."""

    node = (
        db.get(SupplyChainNode, assumption.related_node_id)
        if assumption.related_node_id is not None
        else None
    )
    evidence_count, evidence = directional_evidence(
        db, thesis_id, assumption.id, entry["look_for"]
    )
    system, opening = render_agent_prompt(
        {
            "assumption": assumption.description,
            "importance": assumption.importance,
            "node": node.name if node is not None else "none",
            "mode": entry["mode"],
            "look_for": entry["look_for"],
            "max_turns": str(budget.max_turns),
            "max_tool_calls": str(budget.max_tool_calls),
            "evidence_count": evidence_count,
            "evidence": evidence,
            "diagnostics": first_round_diagnostics(plans),
        }
    )
    return AgentTask(
        assumption_id=assumption.id,
        mode=entry["mode"],
        system=system,
        opening=opening,
        prompt_version_id=prompt_version_id,
    )


def agent_plan(
    entry: dict[str, Any], outcome: AgentOutcome, looked_with: dict[str, Any]
) -> dict[str, Any]:
    """An agent's outcome as a plan the judging steps and the read pages know.

    channel_counts, candidate_ids, dropped and the three counts are the keys
    every plan has; candidate_ids are the accepted nominations. The rest is
    the agent's own record. why and searched stay here and in the trace; the
    judge never sees them. looked_with is the look_key the agent ran under,
    which a later run compares with its own (last_agent_looks).
    """

    submission = outcome.submission
    if not isinstance(submission, CheckedSubmission):
        submission = None
    accepted = list(submission.accepted_ids) if submission else []

    return {
        "channel_counts": {"agent": len(accepted)},
        "candidate_ids": accepted,
        "dropped": [],
        "judged": 0,
        "skipped_existing": 0,
        "failed": 0,
        "mode": entry["mode"],
        "look_for": entry["look_for"],
        "stop_reason": outcome.stop_reason,
        "exhausted": outcome.exhausted,
        "error": outcome.error,
        "turns": outcome.turns,
        "tool_calls": outcome.tool_calls,
        "tool_errors": outcome.tool_errors,
        "usage": outcome.usage,
        "outcome": submission.outcome if submission else None,
        "nominated_ids": list(submission.nominated_ids) if submission else [],
        "rejected": [
            {"signal_id": dropped.id, "reason": dropped.reason}
            for dropped in (submission.dropped if submission else ())
        ],
        "whys": (
            {str(key): why for key, why in submission.whys.items()}
            if submission
            else {}
        ),
        "passages_without_signal": (
            list(submission.passages_without_signal) if submission else []
        ),
        "searched": submission.searched if submission else "",
        "looked_with": looked_with,
    }


def check_agent_prompt(db: Session, run: PipelineRun) -> int:
    """The agent's counterpart of check_run_can_continue's judge check: one
    run runs one agent prompt, so its ledger can say which. Returns its id."""

    current = agent_prompt_version_id(db)

    if current is None:
        raise StepRefusedError(
            "The agent template in code is not recorded in prompt_versions, so "
            "this run could not say which prompt ran its agents. Register it: "
            "backend.scripts.register_prompt_version --task thesis_agent "
            "--version <label>."
        )

    recorded = run.run_metadata["prompt_version_ids"].get(AGENT_TASK_TYPE)

    if recorded is None:
        # Unrecorded when the run opened; no agent has run since, as this
        # step refuses until it is.
        ledger = copy.deepcopy(run.run_metadata)
        ledger["prompt_version_ids"][AGENT_TASK_TYPE] = current
        run.run_metadata = ledger
        db.commit()
    elif recorded != current:
        message = (
            f"The agent template changed since run {run.id} opened (prompt version "
            f"{recorded}, now {current}); the run was closed. Open a new run."
        )
        close_run_as_failed(db, run, message)
        raise StepRefusedError(message)

    return current


def run_next_agent(
    *,
    db: Session,
    thesis: InvestmentThesis,
    run: PipelineRun,
    provider: LLMProvider,
    search: PassageSearch,
    prompt_version_id: int,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Run the first queued agent and write its outcome to the ledger.

    The queue moves on whatever the agent did: an agent that stopped without
    submitting leaves round one's result as it was, and says why.
    """

    ledger = copy.deepcopy(run.run_metadata)
    entry = ledger["agent"]["queue"][0]
    key = str(entry["assumption_id"])
    assumption = db.get(ThesisAssumption, entry["assumption_id"])
    budget = budget_from(ledger["strategies"][AGENT_STRATEGY])
    trace = RunTrace(stored_path(ledger["trace_file"]), trace_id=run.id)

    if assumption is None:
        ledger["agent"]["skipped"][key] = "assumption_gone"
    else:
        plans = ledger["assumptions"].setdefault(key, {})
        task = build_task(
            db,
            thesis_id=thesis.id,
            assumption=assumption,
            entry=entry,
            plans=plans,
            prompt_version_id=prompt_version_id,
            budget=budget,
        )
        tools = ThesisAgentTools(
            db,
            thesis_id=thesis.id,
            assumption_id=assumption.id,
            search=search,
            max_nominations=budget.max_nominations,
        )
        outcome = run_agent(task, provider, tools, trace, budget=budget, clock=clock)
        looked_with = look_key(
            ledger,
            prompt_version_id=prompt_version_id,
            mode=entry["mode"],
            look_for=entry["look_for"],
            description=assumption.description,
        )
        plan = agent_plan(entry, outcome, looked_with)
        plans[AGENT_STRATEGY] = plan
        ledger["totals"]["planned"] += len(plan["candidate_ids"])
        trace.candidates(
            assumption_id=assumption.id,
            strategy=f"{AGENT_STRATEGY}/{entry['mode']}",
            channel_counts=plan["channel_counts"],
            dropped_count=len(plan["rejected"]),
        )

    ledger["agent"]["queue"] = ledger["agent"]["queue"][1:]
    run.run_metadata = ledger
    db.commit()


# --- the step dispatcher ------------------------------------------------------------


@dataclass(frozen=True)
class MappingStep:
    run: PipelineRun
    # What the next step will do: judging, agent, or done once closed.
    phase: str


def owed_pairs(db: Session, run: PipelineRun, thesis: InvestmentThesis) -> bool:
    return bool(pending_pairs(run.run_metadata, existing_impact_ids(db, thesis.id)))


def queued_agents(run: PipelineRun) -> list[dict[str, Any]]:
    agent = run.run_metadata.get("agent")
    return (agent or {}).get("queue") or []


def settle(db: Session, run: PipelineRun, thesis: InvestmentThesis) -> str:
    """The run's phase after a step. Plans the agents when round one has just
    ended, and closes the run when nothing is left."""

    if run.status == RunStatus.SUCCESS:
        return "done"
    if owed_pairs(db, run, thesis):
        return "judging"

    agent = run.run_metadata.get("agent")
    if agent is not None and agent["queue"] is None:
        plan_agents(db, run, thesis)
        db.commit()
    if queued_agents(run):
        return "agent"

    close_run(db, run, thesis)
    return "done"


def advance_mapping_run(
    *,
    db: Session,
    thesis: InvestmentThesis,
    run_id: int,
    provider: LLMProvider,
    search: PassageSearch,
    max_pairs: int,
    workers: int = 1,
    time_budget_seconds: float = STEP_TIME_BUDGET_SECONDS,
    clock: Callable[[], float] = time.monotonic,
) -> MappingStep:
    """Do a run's next piece of work: judge owed pairs first, then run the
    next queued agent; close when neither is left (§2.5 分步 API).

    Pairs come first so that an agent's nominations are judged before the next
    agent runs, and a run cut short loses as little as possible.
    """

    run = find_mapping_run(db, thesis.id, run_id)

    if run.status == RunStatus.SUCCESS:
        return MappingStep(run=run, phase="done")

    if (
        run.status == RunStatus.RUNNING
        and not owed_pairs(db, run, thesis)
        and queued_agents(run)
    ):
        check_run_can_continue(db, run, thesis, provider)
        prompt_version_id = check_agent_prompt(db, run)
        run_next_agent(
            db=db,
            thesis=thesis,
            run=run,
            provider=provider,
            search=search,
            prompt_version_id=prompt_version_id,
            clock=clock,
        )
    else:
        judge_next_pairs(
            db=db,
            thesis=thesis,
            run_id=run_id,
            provider=provider,
            max_pairs=max_pairs,
            workers=workers,
            time_budget_seconds=time_budget_seconds,
            clock=clock,
        )

    return MappingStep(run=run, phase=settle(db, run, thesis))
