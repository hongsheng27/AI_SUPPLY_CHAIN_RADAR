"""Batch evidence mapping, one step per request (week-10.md §1.4, §2.5).

A thesis's first round is 80 to 320 judge calls of about four seconds each,
more than one request can hold. So the work is split: the first request opens
a run and plans it, later requests judge a few pairs each (10.14), and the
last one closes the run (10.15). Everything a later step needs is kept in the
run's ledger, PipelineRun.run_metadata, so a step can come from a page that
was reloaded in between.

Opening calls no model: it reads the evidence states, plans the candidates
and writes the plan down. A judging step calls the judge pair by pair and
commits each pair on its own, so a step cut short keeps what it paid for.
"""

import copy
from dataclasses import dataclass
from functools import partial
from pathlib import Path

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
from backend.app.schemas.thesis import ThesisStatus
from backend.app.services.candidate_generation import (
    RetrievalV1Strategy,
    load_signal_pool,
)
from backend.app.services.run_trace import TRACE_DIR, RunTrace
from backend.app.services.thesis_service import (
    create_thesis_impact,
    current_impacts_by_assumption,
    derive_assumption_evidence_state,
    existing_impact_ids,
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
    here, and 10.14 decides what a judging step requires.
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
    drops out, so a step sent twice judges nothing twice. A pair that failed in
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

    One run has one model and one judge prompt, so its ledger can say what made
    every judgment in it. A run that can no longer keep to that is closed as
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


def judge_pair(
    *,
    db: Session,
    thesis: InvestmentThesis,
    assumption_id: int,
    signal_id: int,
    provider: LLMProvider,
) -> str:
    """Judge one pair and store the judgment; returns its impact."""

    assumption = db.get(ThesisAssumption, assumption_id)
    signal = db.get(ExtractedSignal, signal_id)

    if assumption is None or signal is None:
        raise LookupError(
            f"Assumption {assumption_id} or signal {signal_id} no longer exists."
        )

    impact = create_thesis_impact(
        db=db,
        thesis=thesis,
        assumption=assumption,
        signal=signal,
        provider=provider,
    )

    return impact.impact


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


def judge_next_pairs(
    *,
    db: Session,
    thesis: InvestmentThesis,
    run_id: int,
    provider: LLMProvider,
    max_pairs: int,
) -> JudgingStep:
    """Judge up to max_pairs of the pairs the run still owes.

    Commits after each pair, unlike the opening step: a judged pair has been
    paid for, so it is saved before the next call. A pair that fails is rolled
    back, counted and left for the next run, and the step goes on (§1.4 step 4).
    The step that leaves nothing owed closes the run in the same request.
    """

    if max_pairs < 1:
        raise ValueError("max_pairs must be at least 1.")

    run = find_mapping_run(db, thesis.id, run_id)

    if run.status == RunStatus.SUCCESS:
        # Closed already, perhaps by a step whose answer was lost on the way:
        # answer again from the ledger, calling nothing.
        return JudgingStep(run=run, judged=0, failed=0, remaining=0)

    prompt_version_id = check_run_can_continue(db, run, thesis, provider)

    pending = pending_pairs(run.run_metadata, existing_impact_ids(db, thesis.id))
    # The file the run opened with, so every step's lines land in one place.
    trace = RunTrace(stored_path(run.run_metadata["trace_file"]), trace_id=run.id)
    judged = failed = 0

    for assumption_id, strategy, signal_id in pending[:max_pairs]:
        try:
            impact = trace.llm_call(
                task="judge",
                provider=provider,
                call=partial(
                    judge_pair,
                    db=db,
                    thesis=thesis,
                    assumption_id=assumption_id,
                    signal_id=signal_id,
                    provider=provider,
                ),
                prompt_version_id=prompt_version_id,
            )
        # The per-pair isolation boundary, as in batch extraction: the error is
        # in the trace, and the pair waits for the next run.
        except Exception:  # noqa: BLE001
            db.rollback()
            outcome, impact = "failed", None
            failed += 1
        else:
            outcome = "judged"
            judged += 1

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

    remaining = len(pending) - judged - failed
    if remaining == 0:
        close_run(db, run, thesis)

    return JudgingStep(run=run, judged=judged, failed=failed, remaining=remaining)


# --- closing ----------------------------------------------------------------------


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
