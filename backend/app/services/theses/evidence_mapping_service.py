"""Batch evidence mapping, one step per request (week-10.md §1.4, §2.5).

A thesis's first round is 80 to 320 judge calls of about four seconds each,
more than one request can hold. So the work is split: the first request opens
a run and plans it, later requests judge a few pairs each (10.14), and the
last one closes the run (10.15). Everything a later step needs is kept in the
run's ledger, PipelineRun.run_metadata, so a step can come from a page that
was reloaded in between.

Opening calls no model: it reads the evidence states, plans the candidates
and writes the plan down. A judging step sends several pairs to the judge at
once and commits each pair on its own as its answer comes back, so a step cut
short keeps what it paid for.
"""

import copy
import threading
import time
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import anthropic
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.ai.prompts.map_thesis_impact import THESIS_IMPACT_PROMPT_TEMPLATE
from backend.app.ai.providers.base import LLMProvider
from backend.app.core.database import ROOT_DIR
from backend.app.models import (
    ExtractedSignal,
    InvestmentThesis,
    PipelineRun,
    PromptVersion,
    ThesisAssumption,
)
from backend.app.schemas.evidence_mapping import ChangedAssumption
from backend.app.schemas.source_detail import RunStatus
from backend.app.schemas.thesis import ThesisImpactMappingResult, ThesisStatus
from backend.app.services.common.run_trace import TRACE_DIR, RunTrace, describe_error
from backend.app.services.theses.candidate_generation import (
    RetrievalV1Strategy,
    load_signal_pool,
)
from backend.app.services.theses.thesis_service import (
    JudgeRequest,
    ask_judge,
    current_impacts_by_assumption,
    derive_assumption_evidence_state,
    existing_impact_ids,
    judge_request,
    store_thesis_impact,
)

RUN_TYPE = "thesis_evidence_mapping"


class MappingRefusedError(Exception):
    """The thesis cannot start a mapping run now; nothing was written."""


@dataclass(frozen=True)
class OpenedRun:
    run: PipelineRun
    # Candidate pairs not judged before this run: what the judging steps owe.
    total_pairs: int


def find_open_run(db: Session, thesis_id: int) -> PipelineRun | None:
    return db.scalar(
        select(PipelineRun)
        .where(
            PipelineRun.run_type == RUN_TYPE,
            PipelineRun.status == RunStatus.RUNNING,
            PipelineRun.run_metadata["thesis_id"].as_integer() == thesis_id,
        )
        .order_by(PipelineRun.id)
        .limit(1)
    )


def thesis_assumptions(db: Session, thesis_id: int) -> list[ThesisAssumption]:
    return list(
        db.scalars(
            select(ThesisAssumption)
            .where(ThesisAssumption.thesis_id == thesis_id)
            .order_by(ThesisAssumption.id)
        )
    )


def evidence_states(
    db: Session,
    thesis_id: int,
    assumptions: list[ThesisAssumption],
) -> dict[str, str]:
    """Each assumption's state now, by the rule every page uses (§2.1).

    Keyed by the id as a string, since the ledger is JSON and JSON keys are.
    """

    impacts = current_impacts_by_assumption(db, thesis_id=thesis_id)

    return {
        str(assumption.id): derive_assumption_evidence_state(
            impacts.get(assumption.id, ())
        ).value
        for assumption in assumptions
    }


def judge_prompt_version_id(db: Session) -> int | None:
    """The recorded version of the judge template in code, if it is recorded.

    Matched on the text, as extraction matches its own. Unlike extraction,
    opening a run does not refuse an unrecorded template: no judge call happens
    here, and a judging step refuses until it is recorded
    (check_run_can_continue).
    """

    return db.scalar(
        select(PromptVersion.id)
        .where(
            PromptVersion.task_type == "thesis_impact",
            PromptVersion.prompt_text == THESIS_IMPACT_PROMPT_TEMPLATE,
        )
        .order_by(PromptVersion.id.desc())
        .limit(1)
    )


def name_of(provider: object) -> str:
    """A provider's model, or its class where it has none (the mocks)."""

    return getattr(provider, "model", None) or type(provider).__name__


def repo_path(path: Path) -> str:
    """Relative to the repo when inside it, so the ledger reads the same on
    every machine."""

    return (
        str(path.relative_to(ROOT_DIR)) if path.is_relative_to(ROOT_DIR) else str(path)
    )


def stored_path(path: str) -> Path:
    """A path as repo_path wrote it, back to a full one."""

    return Path(path) if Path(path).is_absolute() else ROOT_DIR / path


def open_mapping_run(
    *,
    db: Session,
    thesis: InvestmentThesis,
    strategy: RetrievalV1Strategy,
    provider: LLMProvider,
    trace_dir: Path | None = None,
) -> OpenedRun:
    """Plan a run and write the plan to a new ledger row, flushed, not committed.

    The plan is worked out before the row is added, so a failure on the way,
    such as the embedding service refusing, leaves no half-opened run behind.
    """

    if thesis.status != ThesisStatus.CONFIRMED:
        raise MappingRefusedError(
            f"Only a confirmed thesis maps evidence; this one is {thesis.status}."
        )

    # One run per thesis at a time: a second would judge the same pairs, and
    # the duplicate check cannot stop two runs that read it at the same time.
    # An open run is resumed, not replaced, even one a crash left behind.
    open_run = find_open_run(db, thesis.id)
    if open_run is not None:
        raise MappingRefusedError(
            f"Run {open_run.id} for this thesis is still open; "
            f"continue it with run_id {open_run.id}."
        )

    assumptions = thesis_assumptions(db, thesis.id)
    before_states = evidence_states(db, thesis.id, assumptions)
    pool = load_signal_pool(db)
    judged = existing_impact_ids(db, thesis.id)

    candidate_sets = {
        assumption.id: strategy.generate(
            db=db,
            thesis=thesis,
            assumption=assumption,
            pool=pool,
        )
        for assumption in assumptions
    }

    plans: dict[str, dict[str, object]] = {}
    total_pairs = 0
    skipped_existing = 0

    for assumption_id, candidate_set in candidate_sets.items():
        candidate_ids = [candidate.signal_id for candidate in candidate_set.candidates]
        already_judged = sum(
            (assumption_id, signal_id) in judged for signal_id in candidate_ids
        )
        total_pairs += len(candidate_ids) - already_judged
        skipped_existing += already_judged

        plans[str(assumption_id)] = {
            strategy.name: {
                "channel_counts": candidate_set.channel_counts,
                # In rank order; the judging steps go through them in it.
                "candidate_ids": candidate_ids,
                "dropped": candidate_set.dropped,
                "judged": 0,
                "skipped_existing": already_judged,
                "failed": 0,
            }
        }

    run = PipelineRun(
        run_type=RUN_TYPE,
        status=RunStatus.RUNNING,
        started_at=func.now(),
    )
    db.add(run)
    db.flush()

    trace = RunTrace.for_run(
        run.id,
        db.get_bind().url.database,
        trace_dir if trace_dir is not None else TRACE_DIR,
    )
    for assumption_id, candidate_set in candidate_sets.items():
        trace.candidates(
            assumption_id=assumption_id,
            strategy=candidate_set.strategy,
            channel_counts=candidate_set.channel_counts,
            dropped_count=len(candidate_set.dropped),
        )

    run.run_metadata = {
        "thesis_id": thesis.id,
        "before_states": before_states,
        # The same for every assumption; empty only if there were none.
        "strategies": {
            candidate_set.strategy: candidate_set.params
            for candidate_set in candidate_sets.values()
        },
        "model": name_of(provider),
        # Reasoning changes how the judge decides, so a run keeps one setting
        # as it keeps one model. Extraction runs record it the same way.
        "thinking_budget": getattr(provider, "thinking_budget", None),
        "prompt_version_ids": {"thesis_impact": judge_prompt_version_id(db)},
        "signal_pool": {
            "count": len(pool.signals),
            "fingerprint": list(pool.fingerprint),
        },
        "embeddings": {
            "model": name_of(strategy.embeddings.provider),
            # Summaries sent to the embedding service while planning.
            "texts_embedded": strategy.embeddings.texts_embedded,
        },
        "assumptions": plans,
        "totals": {
            "planned": total_pairs,
            "judged": 0,
            "skipped_existing": skipped_existing,
            "failed": 0,
        },
        "trace_file": repo_path(trace.path),
    }
    db.flush()

    return OpenedRun(run=run, total_pairs=total_pairs)


# --- judging steps --------------------------------------------------------------


class RunNotFoundError(Exception):
    """No mapping run with that id belongs to this thesis."""


class StepRefusedError(Exception):
    """This step cannot judge now; nothing was judged."""


class JudgeUnavailableError(Exception):
    """The judge provider gave no answer; the pair it was asked about is owed."""


# A connection error, or an error status from the provider's API: the provider
# failed, not the pair. The SDK has already retried it twice. A bad answer is
# not one of these and fails only its own pair. Both real providers speak the
# Anthropic API, DeepInfra through its compatible endpoint.
PROVIDER_FAILURES = (anthropic.APIConnectionError, anthropic.APIStatusError)

# A step takes no new pair after this many seconds, so its request ends well
# before the page stops waiting: Node's fetch gives up after 300 s without an
# answer. A judge call takes seconds without reasoning and can take a minute
# with it. A step still judges at least one pair, so every step moves the run.
STEP_TIME_BUDGET_SECONDS = 90.0


@dataclass(frozen=True)
class JudgingStep:
    run: PipelineRun
    # This step's pairs, judged or failed.
    judged: int
    failed: int
    # Pairs the run still owes after this step.
    remaining: int

    @property
    def closed(self) -> bool:
        return self.run.status == RunStatus.SUCCESS


def find_mapping_run(db: Session, thesis_id: int, run_id: int) -> PipelineRun:
    run = db.get(PipelineRun, run_id)

    if (
        run is None
        or run.run_type != RUN_TYPE
        or (run.run_metadata or {}).get("thesis_id") != thesis_id
    ):
        raise RunNotFoundError(f"Run {run_id} is not a mapping run of this thesis.")

    return run


def pending_pairs(
    ledger: dict,
    judged: dict[tuple[int, int], int],
) -> list[tuple[int, str, int]]:
    """(assumption id, strategy, signal id) for every pair the run still owes.

    Worked out again on every step rather than kept as a cursor: a pair judged
    anywhere, by an earlier step or by another path, is in the judged table and
    drops out, so a step sent again judges nothing twice. That holds because
    steps of one thesis run one at a time (the route's one_step_at_a_time): a
    step reads this list once, when it starts. A pair that failed in
    this run is not tried again in it, or one bad pair would keep the run from
    ever finishing; the next run plans it afresh. In assumption order, then in
    each plan's rank order.
    """

    pairs: list[tuple[int, str, int]] = []
    seen: set[tuple[int, int]] = set()

    for assumption_key in sorted(ledger["assumptions"], key=int):
        assumption_id = int(assumption_key)
        plans = ledger["assumptions"][assumption_key]
        # Across strategies: a pair that failed under one is not tried under
        # another in the same run.
        failed_ids = {
            signal_id
            for plan in plans.values()
            for signal_id in plan.get("failed_ids", [])
        }
        for strategy, plan in plans.items():
            for signal_id in plan["candidate_ids"]:
                pair = (assumption_id, signal_id)
                if pair in judged or pair in seen or signal_id in failed_ids:
                    continue
                seen.add(pair)
                pairs.append((assumption_id, strategy, signal_id))

    return pairs


def close_run_as_failed(db: Session, run: PipelineRun, message: str) -> None:
    run.status = RunStatus.FAILED
    run.ended_at = func.now()
    run.error_message = message
    db.commit()


def check_run_can_continue(
    db: Session,
    run: PipelineRun,
    thesis: InvestmentThesis,
    provider: LLMProvider,
) -> int:
    """Refuse a step that would mix judgments the ledger could not describe.

    One run has one model, one reasoning setting and one judge prompt, so its
    ledger can say what made every judgment in it. A run that can no longer
    keep to that is closed as
    failed, which frees the thesis to open a new one; the pairs it judged stay
    judged and are not paid for again. Returns the judge prompt version id.
    """

    if run.status != RunStatus.RUNNING:
        raise StepRefusedError(f"Run {run.id} is {run.status}; open a new run.")

    ledger = run.run_metadata or {}

    if thesis.status != ThesisStatus.CONFIRMED:
        message = f"The thesis is {thesis.status}, so run {run.id} cannot continue."
        close_run_as_failed(db, run, message)
        raise StepRefusedError(message)

    if name_of(provider) != ledger["model"]:
        message = (
            f"Run {run.id} judges with {ledger['model']}, and this request's model "
            f"is {name_of(provider)}; the run was closed. Open a new run."
        )
        close_run_as_failed(db, run, message)
        raise StepRefusedError(message)

    budget = getattr(provider, "thinking_budget", None)

    # .get: a run opened before the ledger recorded it reads as None.
    if budget != ledger.get("thinking_budget"):
        message = (
            f"Run {run.id} judges with a thinking budget of "
            f"{ledger.get('thinking_budget')}, and this request's is {budget}; "
            "the run was closed. Open a new run."
        )
        close_run_as_failed(db, run, message)
        raise StepRefusedError(message)

    current = judge_prompt_version_id(db)

    if current is None:
        # Fixable without losing the run: register the template, then retry.
        raise StepRefusedError(
            "The judge template in code is not recorded in prompt_versions, so "
            "this run could not say which prompt judged its pairs. Register it: "
            "backend.scripts.register_prompt_version --task thesis_impact "
            "--version <label>."
        )

    recorded = ledger["prompt_version_ids"]["thesis_impact"]

    if recorded is None:
        # Unrecorded when the run opened. No pair can have been judged since,
        # as a step refuses until it is, so every judgment the run makes comes
        # from this version.
        updated = copy.deepcopy(ledger)
        updated["prompt_version_ids"]["thesis_impact"] = current
        run.run_metadata = updated
        db.commit()
    elif recorded != current:
        message = (
            f"The judge template changed since run {run.id} opened (prompt version "
            f"{recorded}, now {current}); the run was closed. Open a new run."
        )
        close_run_as_failed(db, run, message)
        raise StepRefusedError(message)

    return current


def pair_rows(
    db: Session,
    assumption_id: int,
    signal_id: int,
) -> tuple[ThesisAssumption, ExtractedSignal]:
    assumption = db.get(ThesisAssumption, assumption_id)
    signal = db.get(ExtractedSignal, signal_id)

    if assumption is None or signal is None:
        raise LookupError(
            f"Assumption {assumption_id} or signal {signal_id} no longer exists."
        )

    return assumption, signal


def record_outcome(
    run: PipelineRun,
    *,
    assumption_id: int,
    strategy: str,
    signal_id: int,
    outcome: str,
) -> None:
    """Count one pair in the ledger, in its plan and in the totals.

    A new dict is assigned, since a change made inside the JSON is not saved.
    """

    ledger = copy.deepcopy(run.run_metadata)
    plan = ledger["assumptions"][str(assumption_id)][strategy]

    plan[outcome] += 1
    ledger["totals"][outcome] += 1
    if outcome == "failed":
        plan.setdefault("failed_ids", []).append(signal_id)

    run.run_metadata = ledger


@dataclass
class StepTally:
    judged: int = 0
    failed: int = 0
    # Set once no further pair may be sent in this step.
    out_of_time: bool = False
    unavailable: Exception | None = None


def judge_next_pairs(
    *,
    db: Session,
    thesis: InvestmentThesis,
    run_id: int,
    provider: LLMProvider,
    max_pairs: int,
    workers: int = 1,
    time_budget_seconds: float = STEP_TIME_BUDGET_SECONDS,
    clock: Callable[[], float] = time.monotonic,
) -> JudgingStep:
    """Judge up to max_pairs of the pairs the run still owes, workers at a time.

    Only the judge's calls run on other threads, each thread through its own
    copy of the provider (LLMProvider.for_thread); reading the rows, writing
    the judgments and the ledger stay on this thread, with the session. Pairs
    are sent in rank order, a new one as each answer comes back, and with one
    worker the step judges them one after another.

    Commits after each pair, unlike the opening step: a judged pair has been
    paid for, so it is saved as soon as its answer is back. A pair that fails
    is rolled back, counted and left for the next run, and the step goes on
    (§1.4 step 4). A provider that gives no answer stops the step instead: no
    further pair is sent, the calls already made are waited for and saved,
    and the pair it did not answer stays owed. That failure is the
    provider's, and every pair sent after it would share it. Once the time
    budget is spent no pair is sent, though the step still judges at least
    one. The step that leaves nothing owed closes the run in the same request,
    unless the run still has its agent phase ahead (agent_stage, 10.29).
    """

    if max_pairs < 1:
        raise ValueError("max_pairs must be at least 1.")
    if workers < 1:
        raise ValueError("workers must be at least 1.")

    run = find_mapping_run(db, thesis.id, run_id)

    if run.status == RunStatus.SUCCESS:
        # Closed already, perhaps by a step whose answer was lost on the way:
        # answer again from the ledger, calling nothing.
        return JudgingStep(run=run, judged=0, failed=0, remaining=0)

    prompt_version_id = check_run_can_continue(db, run, thesis, provider)

    pending = pending_pairs(run.run_metadata, existing_impact_ids(db, thesis.id))
    batch = pending[:max_pairs]
    # The file the run opened with, so every step's lines land in one place.
    trace = RunTrace(stored_path(run.run_metadata["trace_file"]), trace_id=run.id)
    tally = StepTally()
    thread_providers = threading.local()
    started = clock()

    def ask(request: JudgeRequest) -> ThesisImpactMappingResult:
        # On a worker thread: the call alone, through this thread's provider.
        own = getattr(thread_providers, "provider", None)
        if own is None:
            own = thread_providers.provider = provider.for_thread()

        return trace.llm_call(
            task="judge",
            provider=own,
            call=partial(ask_judge, request, own),
            prompt_version_id=prompt_version_id,
        )

    def finish(pair: tuple[int, str, int], impact: str | None) -> None:
        assumption_id, strategy, signal_id = pair
        outcome = "failed" if impact is None else "judged"

        record_outcome(
            run,
            assumption_id=assumption_id,
            strategy=strategy,
            signal_id=signal_id,
            outcome=outcome,
        )
        trace.pair(
            assumption_id=assumption_id,
            signal_id=signal_id,
            outcome=outcome,
            impact=impact,
        )
        db.commit()

        if impact is None:
            tally.failed += 1
        else:
            tally.judged += 1

    def save(pair: tuple[int, str, int], answer: Future) -> None:
        error = answer.exception()

        if isinstance(error, PROVIDER_FAILURES):
            # Nothing came back to judge, so nothing is counted: this pair
            # stays owed, and no further pair is sent.
            if tally.unavailable is None:
                tally.unavailable = error
            return
        if error is not None and not isinstance(error, Exception):
            # The process stopping, not the pair failing.
            raise error
        if error is not None:
            # The per-pair isolation boundary, as in batch extraction: the
            # error is in the trace, and the pair waits for the next run.
            finish(pair, None)
            return

        assumption_id, _, signal_id = pair
        try:
            assumption, signal = pair_rows(db, assumption_id, signal_id)
            impact = store_thesis_impact(
                db=db,
                thesis=thesis,
                assumption=assumption,
                signal=signal,
                result=answer.result(),
            )
        except Exception:  # noqa: BLE001
            db.rollback()
            finish(pair, None)
        else:
            finish(pair, impact.impact)

    in_flight: dict[Future, tuple[int, tuple[int, str, int]]] = {}
    sent = 0

    def send_more(executor: ThreadPoolExecutor) -> None:
        nonlocal sent

        while (
            tally.unavailable is None
            and not tally.out_of_time
            and len(in_flight) < workers
            and sent < len(batch)
        ):
            if sent and clock() - started >= time_budget_seconds:
                tally.out_of_time = True
                return

            index, pair = sent, batch[sent]
            sent += 1
            assumption_id, _, signal_id = pair
            try:
                assumption, signal = pair_rows(db, assumption_id, signal_id)
                # Plain text, so the worker never touches the session or the
                # rows, which expire at every commit.
                request = judge_request(
                    thesis=thesis, assumption=assumption, signal=signal
                )
            except Exception:  # noqa: BLE001
                finish(pair, None)
                continue

            in_flight[executor.submit(ask, request)] = (index, pair)

    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="judge") as pool:
        send_more(pool)
        while in_flight:
            done, _ = wait(in_flight, return_when=FIRST_COMPLETED)
            # In the order they were sent, when several came back together.
            for answer in sorted(done, key=lambda future: in_flight[future][0]):
                _, pair = in_flight.pop(answer)
                save(pair, answer)
            send_more(pool)

    if tally.unavailable is not None:
        raise JudgeUnavailableError(
            "The judge provider gave no answer "
            f"({describe_error(tally.unavailable)}). Run {run_id} stays open "
            "with the pairs it did not answer still owed; continue it once the "
            "provider answers again."
        ) from tally.unavailable

    judged, failed = tally.judged, tally.failed
    remaining = len(pending) - judged - failed
    if remaining == 0 and not agent_phase_ahead(run.run_metadata):
        close_run(db, run, thesis)

    return JudgingStep(run=run, judged=judged, failed=failed, remaining=remaining)


# --- closing ----------------------------------------------------------------------


def agent_phase_ahead(ledger: dict) -> bool:
    """Whether the run still has agents to plan or to run (10.29). A run opened
    without an agent phase has no "agent" entry and closes as it always did."""

    agent = ledger.get("agent")
    return agent is not None and (agent["queue"] is None or bool(agent["queue"]))


def close_run(db: Session, run: PipelineRun, thesis: InvestmentThesis) -> None:
    """Close a run that owes no more pairs (§1.4 steps 8 and 9).

    Each assumption's state now goes into the ledger beside its state before,
    so what the run changed can be read back after it closed. Everywhere else
    the states are still worked out on reading (§2.6). Pairs that failed do not
    stop a run closing as a success: they are counted, and the next run plans
    them again.
    """

    ledger = copy.deepcopy(run.run_metadata)
    ledger["after_states"] = evidence_states(
        db, thesis.id, thesis_assumptions(db, thesis.id)
    )
    run.run_metadata = ledger
    run.status = RunStatus.SUCCESS
    run.ended_at = func.now()
    db.commit()


def changed_assumptions(db: Session, run: PipelineRun) -> list[ChangedAssumption]:
    """The assumptions whose state a closed run changed, in id order (§2.6).

    Read from the ledger's before and after states, so a closed run gives the
    same answer however often it is asked; only the descriptions come from the
    assumptions table.
    """

    ledger = run.run_metadata
    before, after = ledger["before_states"], ledger["after_states"]
    changed_ids = [
        int(key) for key in before if key in after and before[key] != after[key]
    ]

    assumptions = db.scalars(
        select(ThesisAssumption)
        .where(ThesisAssumption.id.in_(changed_ids))
        .order_by(ThesisAssumption.id)
    )

    return [
        ChangedAssumption(
            assumption_id=assumption.id,
            description=assumption.description,
            before=before[str(assumption.id)],
            after=after[str(assumption.id)],
        )
        for assumption in assumptions
    ]
