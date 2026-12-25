"""Reading mapping runs back: the run history and the gap explanations
(week-10.md §2.6, §2.7 item 3).

Read only. Everything comes from the runs' ledgers, so a missing or
inconclusive assumption can say how it was looked for: which strategy, how
many candidates from which channel, how many were judged or failed.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import PipelineRun
from backend.app.schemas.evidence_mapping import (
    AgentProgress,
    EvidenceGap,
    MappingRunListResponse,
    MappingRunSummary,
    RunTotals,
    StrategyScan,
)
from backend.app.schemas.source_detail import RunStatus
from backend.app.schemas.thesis import AssumptionEvidenceState
from backend.app.services.theses.evidence_mapping_service import (
    RUN_TYPE,
    changed_assumptions,
)

# No directional evidence: nothing judged, or only neutral and unclear. The
# states the agent's fill_gap mode is for (§2.8).
GAP_STATES = frozenset(
    {
        AssumptionEvidenceState.MISSING,
        AssumptionEvidenceState.INCONCLUSIVE,
    }
)

# agent_stage.AGENT_STRATEGY, the name of an agent's plan in a ledger.
# agent_stage imports this module, so the name cannot be imported from it;
# a test holds the two equal.
AGENT_PLAN = "agent_v1"


def thesis_mapping_runs(db: Session, thesis_id: int) -> list[PipelineRun]:
    """The thesis's mapping runs, newest first."""

    return list(
        db.scalars(
            select(PipelineRun)
            .where(
                PipelineRun.run_type == RUN_TYPE,
                PipelineRun.run_metadata["thesis_id"].as_integer() == thesis_id,
            )
            .order_by(PipelineRun.id.desc())
        )
    )


def run_summary(db: Session, run: PipelineRun) -> MappingRunSummary:
    ledger = run.run_metadata
    totals = ledger["totals"]
    closed = run.status == RunStatus.SUCCESS

    return MappingRunSummary(
        id=run.id,
        status=run.status,
        started_at=run.started_at,
        ended_at=run.ended_at,
        error_message=run.error_message,
        model=ledger["model"],
        strategies=ledger["strategies"],
        prompt_version_ids=ledger["prompt_version_ids"],
        totals=RunTotals(
            planned=totals["planned"],
            judged=totals["judged"],
            skipped_existing=totals["skipped_existing"],
            failed=totals["failed"],
        ),
        # The rule the closing step answers with, so the two never disagree.
        changed_count=len(changed_assumptions(db, run)) if closed else None,
    )


def list_mapping_runs(db: Session, thesis_id: int) -> MappingRunListResponse:
    items = [run_summary(db, run) for run in thesis_mapping_runs(db, thesis_id)]
    return MappingRunListResponse(items=items, total=len(items))


def latest_closed_run(db: Session, thesis_id: int) -> PipelineRun | None:
    """The newest run that closed as a success.

    An open run is half done and a failed one was cut short, so neither says
    how the assumptions were looked for.
    """

    return next(
        (
            run
            for run in thesis_mapping_runs(db, thesis_id)
            if run.status == RunStatus.SUCCESS
        ),
        None,
    )


def evidence_gaps(
    db: Session,
    thesis_id: int,
    assumption_ids: list[int],
) -> dict[int, EvidenceGap]:
    """The gap explanation of each given assumption the latest closed run covered.

    An assumption no closed run covered has none: it has not been looked for.
    The explanation is as of that run; signals extracted since then were not
    among its candidates.
    """

    if not assumption_ids:
        return {}

    run = latest_closed_run(db, thesis_id)
    if run is None:
        return {}

    plans = run.run_metadata["assumptions"]

    return {
        assumption_id: EvidenceGap(
            run_id=run.id,
            ended_at=run.ended_at,
            scans=[
                StrategyScan(
                    strategy=strategy,
                    channel_counts=plan["channel_counts"],
                    candidates=len(plan["candidate_ids"]),
                    dropped=len(plan["dropped"]),
                    judged=plan["judged"],
                    skipped_existing=plan["skipped_existing"],
                    failed=plan["failed"],
                )
                for strategy, plan in plans[str(assumption_id)].items()
            ],
        )
        for assumption_id in assumption_ids
        if str(assumption_id) in plans
    }


def pair_channels(db: Session, thesis_id: int) -> dict[tuple[int, int], str]:
    """Which strategy proposed each (assumption, signal) pair, read back from
    every run's ledger (§2.6 階段三: 從帳本反查，不改 ThesisImpact).

    An agent's plan wins: an agent may nominate only pairs not judged yet, so
    a pair it nominated was judged because it did. Otherwise the pair goes to
    the first-round strategy of the oldest run that planned it, even when it
    was judged before that run and the run skipped it. Runs of every status
    count, since a run cut short may still have judged some pairs. The
    candidates a cap cut were never planned, so they are not read.
    """

    found: dict[tuple[int, int], str] = {}

    for run in reversed(thesis_mapping_runs(db, thesis_id)):
        for assumption_key, plans in run.run_metadata["assumptions"].items():
            for strategy, plan in plans.items():
                for signal_id in plan["candidate_ids"]:
                    pair = (int(assumption_key), signal_id)
                    if strategy == AGENT_PLAN or pair not in found:
                        found[pair] = strategy

    return found


def agent_progress(ledger: dict[str, Any]) -> AgentProgress | None:
    """Round two's progress in a run's ledger; None when the run has no agent
    phase. The queue stays unset until round one is judged (plan_agents);
    ran counts the agent plans written so far."""

    agent = ledger.get("agent")
    if agent is None:
        return None

    queue = agent["queue"]
    return AgentProgress(
        planned=queue is not None,
        ran=sum(AGENT_PLAN in plans for plans in ledger["assumptions"].values()),
        queued=len(queue or []),
    )
