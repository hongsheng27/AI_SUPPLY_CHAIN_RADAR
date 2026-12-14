"""Batch evidence mapping, one step per request (week-10.md §1.4, §2.5).

A thesis's first round is 80 to 320 judge calls of about four seconds each,
more than one request can hold. So the work is split: the first request opens
a run and plans it, later requests judge a few pairs each (10.14), and the
last one closes the run (10.15). Everything a later step needs is kept in the
run's ledger, PipelineRun.run_metadata, so a step can come from a page that
was reloaded in between.

This module opens a run. Opening calls no model: it reads the evidence states,
plans the candidates and writes the plan down.
"""

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.ai.prompts.map_thesis_impact import THESIS_IMPACT_PROMPT_TEMPLATE
from backend.app.ai.providers.base import LLMProvider
from backend.app.core.database import ROOT_DIR
from backend.app.models import (
    InvestmentThesis,
    PipelineRun,
    PromptVersion,
    ThesisAssumption,
)
from backend.app.schemas.source_detail import RunStatus
from backend.app.schemas.thesis import ThesisStatus
from backend.app.services.candidate_generation import (
    RetrievalV1Strategy,
    load_signal_pool,
)
from backend.app.services.run_trace import TRACE_DIR, RunTrace
from backend.app.services.thesis_service import (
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

    trace = RunTrace.for_run(run.id, trace_dir if trace_dir is not None else TRACE_DIR)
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
