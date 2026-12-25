from sqlalchemy import and_, case, select
from sqlalchemy.orm import Session

from backend.app.models import Company, ExtractedSignal, SourceDocument, SupplyChainNode
from backend.app.schemas.workspace import RelationType, TraceableSignalRead
from backend.app.services.signals.extraction_run_service import (
    current_extraction_run_ids,
)

# Newest first, but a signal with neither a company nor a node after all the
# rest: most are macro passages off the AI supply chain (49 in R7's run), which
# would otherwise take the places of a short list.
SIGNAL_LIST_ORDER = (
    case(
        (
            and_(
                ExtractedSignal.company_id.is_(None),
                ExtractedSignal.node_id.is_(None),
            ),
            1,
        ),
        else_=0,
    ),
    ExtractedSignal.id.desc(),
)


def normalize_relation_type(
    value: str,
) -> tuple[RelationType, str | None]:
    try:
        return RelationType(value), None
    except ValueError:
        return (
            RelationType.UNKNOWN,
            f"Stored legacy relation_type '{value}' is outside the v0.4 enum.",
        )


def list_traceable_signals(
    db: Session,
    *,
    company_id: int | None = None,
    node_id: int | None = None,
    signal_type: str | None = None,
    limit: int = 20,
) -> list[TraceableSignalRead]:
    statement = (
        select(
            ExtractedSignal,
            SourceDocument,
            Company.name,
            SupplyChainNode.name,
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
        # The dashboard, the weekly report and the company and node pages all list
        # through here, so a replaced signal would otherwise show on each of them.
        .where(ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids()))
    )

    if company_id is not None:
        statement = statement.where(
            ExtractedSignal.company_id == company_id,
        )
    if node_id is not None:
        statement = statement.where(
            ExtractedSignal.node_id == node_id,
        )
    if signal_type is not None:
        statement = statement.where(
            ExtractedSignal.signal_type == signal_type,
        )

    rows = db.execute(statement.order_by(*SIGNAL_LIST_ORDER).limit(limit)).all()

    return [
        TraceableSignalRead(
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
        )
        for signal, source, company_name, node_name in rows
    ]
