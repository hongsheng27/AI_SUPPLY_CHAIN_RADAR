from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.orm import Session

from backend.app.ai.prompts.map_thesis_impact import (
    THESIS_IMPACT_TOOL_NAME,
    build_thesis_impact_cache_prefix,
    build_thesis_impact_prompt,
    build_thesis_impact_tool,
)
from backend.app.ai.providers.base import LLMProvider
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.supply_chain_node_relation import (
    SupplyChainNodeRelation,
)
from backend.app.models.thesis import (
    InvestmentThesis,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.schemas.thesis import (
    AssumptionEvidenceState,
    GraphDistance,
    ThesisImpactCreate,
    ThesisImpactMappingResult,
    ThesisImpactType,
)
from backend.app.services.signals.extraction_run_service import (
    current_extraction_run_ids,
)


def build_assumption_context(
    assumption: ThesisAssumption,
) -> dict:
    return {
        "description": assumption.description,
        "importance": assumption.importance,
    }


def build_signal_context(
    signal: ExtractedSignal,
) -> dict:
    return {
        "company": signal.company,
        "supply_chain_node": signal.supply_chain_node,
        "signal_type": signal.signal_type,
        "sentiment": signal.sentiment,
        "summary": signal.summary,
        "confidence_level": signal.confidence_level,
        "evidence_level": signal.evidence_level,
        "evidence_directness": signal.evidence_directness,
        "salience": signal.salience,
        "time_horizon": signal.time_horizon,
        "evidence_text": signal.evidence_text,
    }


def calculate_graph_distance(
    *,
    db: Session,
    thesis: InvestmentThesis,
    signal: ExtractedSignal,
) -> GraphDistance:
    thesis_node_id = thesis.related_node_id
    signal_node_id = signal.node_id

    if thesis_node_id is None or signal_node_id is None:
        return GraphDistance.UNCLEAR

    if thesis_node_id == signal_node_id:
        return GraphDistance.DIRECT

    relation_id = db.scalar(
        select(SupplyChainNodeRelation.id)
        .where(
            or_(
                and_(
                    SupplyChainNodeRelation.from_node_id == signal_node_id,
                    SupplyChainNodeRelation.to_node_id == thesis_node_id,
                ),
                and_(
                    SupplyChainNodeRelation.from_node_id == thesis_node_id,
                    SupplyChainNodeRelation.to_node_id == signal_node_id,
                ),
            )
        )
        .limit(1)
    )

    if relation_id is not None:
        return GraphDistance.ONE_HOP

    return GraphDistance.UNCLEAR


# Judging one pair is three steps, so a run can judge several at once
# (evidence_mapping_service): judge_request reads the rows, ask_judge only waits
# on the model, and store_thesis_impact writes. The first and last need the
# session and stay on its thread; ask_judge can run on any.


@dataclass(frozen=True)
class JudgeRequest:
    """What the judge is asked about one pair, as plain text."""

    prompt: str
    # The head every call for the same assumption shares; "" when nothing can
    # be cached (build_thesis_impact_cache_prefix).
    cache_prefix: str


def judge_request(
    *,
    thesis: InvestmentThesis,
    assumption: ThesisAssumption,
    signal: ExtractedSignal,
) -> JudgeRequest:
    if assumption.thesis_id != thesis.id:
        raise ValueError("The assumption does not belong to the specified thesis.")

    assumption_context = build_assumption_context(assumption)

    return JudgeRequest(
        prompt=build_thesis_impact_prompt(
            thesis_title=thesis.title,
            assumption=assumption_context,
            signal=build_signal_context(signal),
        ),
        # Rules, title and assumption repeat on every call for this assumption;
        # whether the cache is read shows in the provider's usage.
        cache_prefix=build_thesis_impact_cache_prefix(
            thesis_title=thesis.title,
            assumption=assumption_context,
        ),
    )


def ask_judge(
    request: JudgeRequest,
    provider: LLMProvider,
) -> ThesisImpactMappingResult:
    """The judge's answer, checked against its schema. Reads no database."""

    raw_result = provider.generate_tool_input(
        prompt=request.prompt,
        tool=build_thesis_impact_tool(),
        tool_name=THESIS_IMPACT_TOOL_NAME,
        cache_prefix=request.cache_prefix,
    )

    return ThesisImpactMappingResult.model_validate(raw_result)


def map_signal_to_assumption(
    *,
    thesis: InvestmentThesis,
    assumption: ThesisAssumption,
    signal: ExtractedSignal,
    provider: LLMProvider,
) -> ThesisImpactMappingResult:
    return ask_judge(
        judge_request(thesis=thesis, assumption=assumption, signal=signal),
        provider,
    )


def store_thesis_impact(
    *,
    db: Session,
    thesis: InvestmentThesis,
    assumption: ThesisAssumption,
    signal: ExtractedSignal,
    result: ThesisImpactMappingResult,
) -> ThesisImpact:
    """Write the judge's answer for one pair; flushed, not committed."""

    impact_input = ThesisImpactCreate(
        thesis_id=thesis.id,
        assumption_id=assumption.id,
        signal_id=signal.id,
        graph_distance=calculate_graph_distance(db=db, thesis=thesis, signal=signal),
        **result.model_dump(mode="json"),
    )

    thesis_impact = ThesisImpact(
        **impact_input.model_dump(mode="json"),
    )
    db.add(thesis_impact)
    db.flush()

    return thesis_impact


def create_thesis_impact(
    *,
    db: Session,
    thesis: InvestmentThesis,
    assumption: ThesisAssumption,
    signal: ExtractedSignal,
    provider: LLMProvider,
) -> ThesisImpact:
    """Judge one pair and write the answer, all on the caller's thread."""

    return store_thesis_impact(
        db=db,
        thesis=thesis,
        assumption=assumption,
        signal=signal,
        result=map_signal_to_assumption(
            thesis=thesis,
            assumption=assumption,
            signal=signal,
            provider=provider,
        ),
    )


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
