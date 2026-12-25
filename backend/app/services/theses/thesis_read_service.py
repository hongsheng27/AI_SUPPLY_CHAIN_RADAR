from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import (
    Company,
    ExtractedSignal,
    InvestmentThesis,
    SourceDocument,
    SupplyChainNode,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.schemas.workspace import (
    ThesisAssumptionRead,
    ThesisDetailResponse,
    ThesisImpactRead,
    ThesisListItem,
    ThesisListResponse,
    TraceableSignalRead,
)
from backend.app.services.theses.mapping_run_read_service import (
    GAP_STATES,
    evidence_gaps,
    pair_channels,
)
from backend.app.services.theses.thesis_service import (
    counts_toward_evidence_state,
    current_impacts_by_assumption,
    derive_assumption_evidence_state,
    find_missing_assumptions,
)

BOUNDARY_NOTE = (
    "This view reports evidence per assumption and missing gaps. It does not "
    "produce an overall thesis verdict, score, position, or target price."
)


def list_theses(db: Session) -> ThesisListResponse:
    theses = db.scalars(
        select(InvestmentThesis).order_by(InvestmentThesis.id.desc())
    ).all()
    items = []
    for thesis in theses:
        assumptions = db.scalars(
            select(ThesisAssumption)
            .where(ThesisAssumption.thesis_id == thesis.id)
            .order_by(ThesisAssumption.id)
        ).all()
        missing = find_missing_assumptions(
            assumptions,
            current_impacts_by_assumption(db, thesis_id=thesis.id),
        )
        items.append(
            ThesisListItem(
                id=thesis.id,
                title=thesis.title,
                status=thesis.status,
                assumption_count=len(assumptions),
                missing_evidence_count=len(missing),
            )
        )
    return ThesisListResponse(items=items, total=len(items))


def _impact_read(
    impact: ThesisImpact,
    signal: ExtractedSignal,
    source: SourceDocument,
    company_name: str | None,
    node_name: str | None,
    found_by: str | None = None,
) -> ThesisImpactRead:
    return ThesisImpactRead(
        id=impact.id,
        signal_id=signal.id,
        impact=impact.impact,
        impact_weight=impact.impact_weight,
        graph_distance=impact.graph_distance,
        reason=impact.reason,
        confidence_level=impact.confidence_level,
        signal=TraceableSignalRead(
            id=signal.id,
            source_document_id=source.id,
            source_title=source.title,
            source_url=source.url,
            extraction_run_id=signal.extraction_run_id,
            company_id=signal.company_id,
            company_name=company_name,
            node_id=signal.node_id,
            node_name=node_name,
            signal_type=signal.signal_type,
            sentiment=signal.sentiment,
            summary=signal.summary,
            confidence_level=signal.confidence_level,
            evidence_level=signal.evidence_level,
            evidence_directness=signal.evidence_directness,
            salience=signal.salience,
            time_horizon=signal.time_horizon,
            evidence_text=signal.evidence_text,
        ),
        found_by=found_by,
    )


def get_thesis_detail(
    db: Session,
    thesis_id: int,
) -> ThesisDetailResponse | None:
    thesis_row = db.execute(
        select(InvestmentThesis, SupplyChainNode.name)
        .outerjoin(
            SupplyChainNode,
            SupplyChainNode.id == InvestmentThesis.related_node_id,
        )
        .where(InvestmentThesis.id == thesis_id)
    ).one_or_none()
    if thesis_row is None:
        return None
    thesis, related_node_name = thesis_row

    assumption_rows = db.execute(
        select(ThesisAssumption, SupplyChainNode.name)
        .outerjoin(
            SupplyChainNode,
            SupplyChainNode.id == ThesisAssumption.related_node_id,
        )
        .where(ThesisAssumption.thesis_id == thesis_id)
        .order_by(ThesisAssumption.id)
    ).all()

    impact_rows = db.execute(
        select(
            ThesisImpact,
            ExtractedSignal,
            SourceDocument,
            Company.name,
            SupplyChainNode.name,
            counts_toward_evidence_state().label("counted"),
        )
        .join(
            ExtractedSignal,
            ExtractedSignal.id == ThesisImpact.signal_id,
        )
        .join(
            SourceDocument,
            SourceDocument.id == ExtractedSignal.source_document_id,
        )
        .outerjoin(Company, Company.id == ExtractedSignal.company_id)
        .outerjoin(
            SupplyChainNode,
            SupplyChainNode.id == ExtractedSignal.node_id,
        )
        .where(ThesisImpact.thesis_id == thesis_id)
        .order_by(ThesisImpact.id)
    ).all()

    orm_impacts_by_assumption: dict[int, list[ThesisImpact]] = defaultdict(list)
    read_impacts_by_assumption: dict[int, list[ThesisImpactRead]] = defaultdict(list)
    superseded_counts: Counter[int] = Counter()
    unassigned_impacts = []
    channels = pair_channels(db, thesis_id)
    for impact, signal, source, company_name, node_name, counted in impact_rows:
        if impact.assumption_id is not None and not counted:
            # Kept, not counted, not listed: its signal was replaced by a later
            # extraction. Only the number is shown.
            superseded_counts[impact.assumption_id] += 1
            continue

        impact_read = _impact_read(
            impact,
            signal,
            source,
            company_name,
            node_name,
            found_by=channels.get((impact.assumption_id, impact.signal_id)),
        )
        if impact.assumption_id is None:
            unassigned_impacts.append(impact_read)
        else:
            orm_impacts_by_assumption[impact.assumption_id].append(impact)
            read_impacts_by_assumption[impact.assumption_id].append(impact_read)

    states = {
        assumption.id: derive_assumption_evidence_state(
            orm_impacts_by_assumption[assumption.id],
        )
        for assumption, _ in assumption_rows
    }
    gaps = evidence_gaps(
        db,
        thesis_id,
        [
            assumption_id
            for assumption_id, state in states.items()
            if state in GAP_STATES
        ],
    )

    assumptions = [
        ThesisAssumptionRead(
            id=assumption.id,
            description=assumption.description,
            related_node_id=assumption.related_node_id,
            related_node_name=assumption_node_name,
            importance=assumption.importance,
            evidence_state=states[assumption.id],
            impacts=read_impacts_by_assumption[assumption.id],
            superseded_impact_count=superseded_counts[assumption.id],
            evidence_gap=gaps.get(assumption.id),
        )
        for assumption, assumption_node_name in assumption_rows
    ]

    return ThesisDetailResponse(
        id=thesis.id,
        title=thesis.title,
        description=thesis.description,
        related_node_id=thesis.related_node_id,
        related_node_name=related_node_name,
        raw_narrative=thesis.raw_narrative,
        status=thesis.status,
        assumptions=assumptions,
        unassigned_impacts=unassigned_impacts,
        boundary_note=BOUNDARY_NOTE,
    )
