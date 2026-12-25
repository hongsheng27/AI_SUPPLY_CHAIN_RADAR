"""An assumption's evidence state: what its judged pairs add up to.

The judge marks each (assumption, signal) pair support, weaken, neutral or
unclear. The state depends only on whether the first two are there:

    missing        no judged pairs
    inconclusive   judged pairs, but none supports or weakens
    supported      at least one supports, and none weakens
    challenged     at least one weakens, and none supports
    mixed          at least one of each

How many there are does not matter: several articles can repeat the same news,
so signals are not independent votes.

The state is worked out each time it is read and never stored. A new judgment
changes it, and so does re-extracting a document, because a judgment on a
replaced signal stops counting (counts_toward_evidence_state). A stored copy
would have to be corrected in both cases, and would be wrong whenever one was
missed. A mapping run does write down the states before and after it
(run_ledger), as a record of what it changed, not as the current answer.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.thesis import ThesisAssumption, ThesisImpact
from backend.app.schemas.thesis import AssumptionEvidenceState, ThesisImpactType
from backend.app.services.common.current_signals import current_extraction_run_ids


def derive_assumption_evidence_state(
    impacts: Sequence[ThesisImpact],
) -> AssumptionEvidenceState:
    if not impacts:
        return AssumptionEvidenceState.MISSING

    impact_types = {ThesisImpactType(impact.impact) for impact in impacts}

    has_support = ThesisImpactType.SUPPORT in impact_types
    has_weaken = ThesisImpactType.WEAKEN in impact_types

    if has_support and has_weaken:
        return AssumptionEvidenceState.MIXED

    if has_weaken:
        return AssumptionEvidenceState.CHALLENGED

    if has_support:
        return AssumptionEvidenceState.SUPPORTED

    return AssumptionEvidenceState.INCONCLUSIVE


def counts_toward_evidence_state() -> ColumnElement[bool]:
    """Whether a judgment counts: its signal is in the generation on display.

    A judgment points at a signal id, and re-extracting a document replaces its
    signals, so judgments on the replaced generation stay in the table. They are
    kept, because deleting them would erase what was decided and on which
    evidence. They stop counting, because the signal they judged is no longer
    shown anywhere: an assumption whose only support sits on a replaced signal is
    missing evidence until the new generation is judged.

    The same rule every signal list applies, so no page counts a judgment on a
    signal it would not show. Needs ExtractedSignal joined to ThesisImpact.
    """

    return ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids())


def current_impacts_by_assumption(
    db: Session,
    *,
    thesis_id: int | None = None,
) -> dict[int, list[ThesisImpact]]:
    """The judgments that count, grouped by the assumption they judge.

    Judgments with no assumption are left out: they never decide a state.
    """

    statement = (
        select(ThesisImpact)
        .join(ExtractedSignal, ExtractedSignal.id == ThesisImpact.signal_id)
        .where(
            ThesisImpact.assumption_id.is_not(None),
            counts_toward_evidence_state(),
        )
        .order_by(ThesisImpact.id)
    )

    if thesis_id is not None:
        statement = statement.where(ThesisImpact.thesis_id == thesis_id)

    grouped: dict[int, list[ThesisImpact]] = defaultdict(list)

    for impact in db.scalars(statement):
        grouped[impact.assumption_id].append(impact)

    return dict(grouped)


def find_missing_assumptions(
    assumptions: Sequence[ThesisAssumption],
    impacts_by_assumption: Mapping[int, Sequence[ThesisImpact]],
) -> list[ThesisAssumption]:
    """The assumptions that no counted judgment speaks to.

    Decided by derive_assumption_evidence_state rather than by an emptiness check
    of its own, so "missing" means the same in a count as on the thesis page.
    """

    missing = []

    for assumption in assumptions:
        state = derive_assumption_evidence_state(
            impacts_by_assumption.get(assumption.id, ())
        )

        if state == AssumptionEvidenceState.MISSING:
            missing.append(assumption)

    return missing


def existing_impact_ids(db: Session, thesis_id: int) -> dict[tuple[int, int], int]:
    """Every (assumption, signal) pair already judged for a thesis, with its id.

    Checked before the provider is called, which is what keeps each pair paid
    for once and makes a repeated batch step safe (week-10.md §2.5), as long as
    the steps of a thesis run one after another, as the route makes them. One query
    for the whole thesis, as batch_extraction_service does, not one per pair.
    Judgments on replaced signals are included: their pairs are still judged,
    and a re-extracted signal has a new id, so it is a new pair anyway.

    Nothing in the database stops a pair from being stored twice; where that
    happened, the first judgment's id is the one returned.
    """

    rows = db.execute(
        select(
            ThesisImpact.id,
            ThesisImpact.assumption_id,
            ThesisImpact.signal_id,
        )
        .where(
            ThesisImpact.thesis_id == thesis_id,
            ThesisImpact.assumption_id.is_not(None),
        )
        .order_by(ThesisImpact.id)
    ).all()

    impact_ids: dict[tuple[int, int], int] = {}
    for row in rows:
        impact_ids.setdefault((row.assumption_id, row.signal_id), row.id)

    return impact_ids
