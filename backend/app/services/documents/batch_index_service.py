from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models import DocumentChunk
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.schemas.source_batch import (
    BatchIndexItemStatus,
    BatchIndexResult,
    BatchIndexSourcesResponse,
    BatchOperationStatus,
)
from backend.app.services.documents.batch_source_selection_service import (
    select_batch_source_documents,
)
from backend.app.services.documents.source_index_service import index_source_document


def get_index_counts_by_source(
    db: Session,
) -> dict[int, tuple[int, int]]:
    statement = (
        select(
            DocumentChunk.source_document_id,
            func.count(DocumentChunk.id),
            func.count(DocumentChunk.embedding),
        )
        .group_by(DocumentChunk.source_document_id)
    )

    return {
        source_id: (int(chunk_count), int(embedded_chunk_count))
        for source_id, chunk_count, embedded_chunk_count in db.execute(
            statement
        ).all()
    }


def run_batch_source_indexing(
    *,
    db: Session,
    provider: EmbeddingProvider,
    source_ids: list[int] | None = None,
) -> BatchIndexSourcesResponse:
    sources = select_batch_source_documents(db, source_ids)
    source_entries = [
        (source, source.id, source.title)
        for source in sources
    ]
    index_counts = get_index_counts_by_source(db)
    provider_name = provider.__class__.__name__
    provider_model = getattr(provider, "model", "mock")
    results: list[BatchIndexResult] = []

    for source, source_id, title in source_entries:
        chunk_count, embedded_chunk_count = index_counts.get(
            source_id,
            (0, 0),
        )

        if chunk_count > 0 and embedded_chunk_count == chunk_count:
            results.append(
                BatchIndexResult(
                    source_id=source_id,
                    title=title,
                    status=BatchIndexItemStatus.SKIPPED,
                    chunk_count=chunk_count,
                    embedded_chunk_count=embedded_chunk_count,
                    created_chunk_count=0,
                    newly_embedded_chunk_count=0,
                )
            )
            continue

        try:
            outcome = index_source_document(
                db=db,
                source=source,
                provider=provider,
            )
        # This is the per-source isolation boundary for indexing failures.
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            results.append(
                BatchIndexResult(
                    source_id=source_id,
                    title=title,
                    status=BatchIndexItemStatus.FAILED,
                    chunk_count=chunk_count,
                    embedded_chunk_count=embedded_chunk_count,
                    created_chunk_count=0,
                    newly_embedded_chunk_count=0,
                    embedding_provider=provider_name,
                    embedding_model=provider_model,
                    error_message=str(exc),
                )
            )
        else:
            results.append(
                BatchIndexResult(
                    source_id=source_id,
                    title=title,
                    status=BatchIndexItemStatus.SUCCESS,
                    chunk_count=outcome.status.chunk_count,
                    embedded_chunk_count=(
                        outcome.status.embedded_chunk_count
                    ),
                    created_chunk_count=outcome.created_chunk_count,
                    newly_embedded_chunk_count=(
                        outcome.newly_embedded_chunk_count
                    ),
                    embedding_provider=outcome.embedding_provider,
                    embedding_model=outcome.embedding_model,
                )
            )

    succeeded = sum(
        result.status == BatchIndexItemStatus.SUCCESS
        for result in results
    )
    failed = sum(
        result.status == BatchIndexItemStatus.FAILED
        for result in results
    )
    skipped = sum(
        result.status == BatchIndexItemStatus.SKIPPED
        for result in results
    )

    if failed == 0:
        batch_status = BatchOperationStatus.SUCCESS
    elif succeeded == 0:
        batch_status = BatchOperationStatus.FAILED
    else:
        batch_status = BatchOperationStatus.PARTIAL

    return BatchIndexSourcesResponse(
        status=batch_status,
        total=len(results),
        succeeded=succeeded,
        failed=failed,
        skipped=skipped,
        results=results,
    )
