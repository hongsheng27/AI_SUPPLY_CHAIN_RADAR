from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models import Company, SourceDocument, SupplyChainNode
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.extraction_run import ExtractionRun
from backend.app.schemas.source_detail import (
    SourceDetailResponse,
    SourceExtractionRunRead,
    SourceSignalRead,
)
from backend.app.schemas.source_document import (
    DocumentLanguage,
    SourceDocumentCreate,
    SourceListItem,
    SourceListResponse,
    SourceRegion,
)
from backend.app.services.common.current_signals import current_extraction_run_ids
from backend.app.services.common.read_service_helpers import SIGNAL_LIST_ORDER
from backend.app.services.documents.source_index_service import (
    get_source_index_status,
)


def get_or_create_source_document(
    db: Session,
    source: SourceDocumentCreate,
) -> tuple[SourceDocument, bool]:
    query = select(SourceDocument)

    if source.url is not None:
        query = query.where(SourceDocument.url == source.url)
    else:
        query = query.where(
            SourceDocument.title == source.title,
            SourceDocument.raw_text == source.raw_text,
        )

    existing_source = db.scalar(query)

    if existing_source is not None:
        return existing_source, False

    source_document = SourceDocument(
        **source.model_dump(mode="json"),
    )

    db.add(source_document)
    # Obtain the database-generated ID without committing the transaction.
    db.flush()

    return source_document, True


def backfill_missing_source_metadata(
    source_document: SourceDocument,
    source: SourceDocumentCreate,
) -> bool:
    """Fill legacy metadata gaps without replacing document content."""
    updates: dict[str, str] = {}

    if source_document.source_name is None and source.source_name is not None:
        updates["source_name"] = source.source_name

    if source_document.published_at is None and source.published_at is not None:
        updates["published_at"] = source.published_at.isoformat()

    if source_document.retrieved_at is None and source.retrieved_at is not None:
        updates["retrieved_at"] = source.retrieved_at.isoformat()

    if (
        source_document.language == DocumentLanguage.UNKNOWN
        and source.language != DocumentLanguage.UNKNOWN
    ):
        updates["language"] = source.language.value

    if (
        source_document.region == SourceRegion.UNKNOWN
        and source.region != SourceRegion.UNKNOWN
    ):
        updates["region"] = source.region.value

    for field_name, value in updates.items():
        setattr(source_document, field_name, value)

    return bool(updates)


def list_source_documents(
    db: Session,
) -> SourceListResponse:
    signal_counts = (
        select(
            ExtractedSignal.source_document_id.label(
                "source_document_id",
            ),
            func.count(ExtractedSignal.id).label(
                "signal_count",
            ),
        )
        .where(ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids()))
        .group_by(ExtractedSignal.source_document_id)
        .subquery()
    )

    extraction_run_counts = (
        select(
            ExtractionRun.source_document_id.label(
                "source_document_id",
            ),
            func.count(ExtractionRun.id).label(
                "extraction_run_count",
            ),
        )
        .group_by(ExtractionRun.source_document_id)
        .subquery()
    )

    statement = (
        select(
            SourceDocument,
            func.coalesce(
                signal_counts.c.signal_count,
                0,
            ).label("signal_count"),
            func.coalesce(
                extraction_run_counts.c.extraction_run_count,
                0,
            ).label("extraction_run_count"),
        )
        .outerjoin(
            signal_counts,
            signal_counts.c.source_document_id == SourceDocument.id,
        )
        .outerjoin(
            extraction_run_counts,
            extraction_run_counts.c.source_document_id == SourceDocument.id,
        )
        .order_by(SourceDocument.id.desc())
    )

    rows = db.execute(statement).all()

    items = [
        SourceListItem(
            id=source_document.id,
            title=source_document.title,
            source_type=source_document.source_type,
            url=source_document.url,
            published_at=source_document.published_at,
            signal_count=int(signal_count),
            extraction_run_count=int(extraction_run_count),
        )
        for (
            source_document,
            signal_count,
            extraction_run_count,
        ) in rows
    ]

    return SourceListResponse(
        items=items,
        total=len(items),
    )


def get_source_detail(
    db: Session,
    source_id: int,
) -> SourceDetailResponse | None:
    source_document = db.get(SourceDocument, source_id)

    if source_document is None:
        return None

    extraction_run_statement = (
        select(ExtractionRun)
        .where(
            ExtractionRun.source_document_id == source_id,
        )
        .order_by(
            ExtractionRun.created_at.desc(),
            ExtractionRun.id.desc(),
        )
    )
    extraction_runs = db.scalars(
        extraction_run_statement,
    ).all()

    signal_statement = (
        select(
            ExtractedSignal,
            Company.name.label("company_name"),
            Company.ticker.label("company_ticker"),
            SupplyChainNode.name.label("node_name"),
        )
        .outerjoin(
            Company,
            Company.id == ExtractedSignal.company_id,
        )
        .outerjoin(
            SupplyChainNode,
            SupplyChainNode.id == ExtractedSignal.node_id,
        )
        .where(
            ExtractedSignal.source_document_id == source_id,
            ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids()),
        )
        .order_by(*SIGNAL_LIST_ORDER)
    )
    signal_rows = db.execute(signal_statement).all()

    return SourceDetailResponse(
        id=source_document.id,
        title=source_document.title,
        source_name=source_document.source_name,
        source_type=source_document.source_type,
        url=source_document.url,
        published_at=source_document.published_at,
        retrieved_at=source_document.retrieved_at,
        language=source_document.language,
        region=source_document.region,
        raw_text=source_document.raw_text,
        search_index=get_source_index_status(db, source_document.id),
        extraction_runs=[
            SourceExtractionRunRead(
                id=run.id,
                source_document_id=run.source_document_id,
                prompt_version_id=run.prompt_version_id,
                model_provider=run.model_provider,
                model_name=run.model_name,
                input_token_count=run.input_token_count,
                output_token_count=run.output_token_count,
                status=run.status,
                error_message=run.error_message,
                created_at=run.created_at,
            )
            for run in extraction_runs
        ],
        signals=[
            SourceSignalRead(
                id=signal.id,
                source_document_id=signal.source_document_id,
                extraction_run_id=signal.extraction_run_id,
                company_id=signal.company_id,
                company_name=company_name,
                company_ticker=company_ticker,
                extracted_company=signal.company,
                node_id=signal.node_id,
                node_name=node_name,
                extracted_node=signal.supply_chain_node,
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
            for (
                signal,
                company_name,
                company_ticker,
                node_name,
            ) in signal_rows
        ],
    )
