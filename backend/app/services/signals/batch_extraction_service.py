from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.schemas.source_batch import (
    BatchExtractionItemStatus,
    BatchExtractionResult,
    BatchExtractSourcesResponse,
    BatchOperationStatus,
)
from backend.app.services.documents.batch_source_selection_service import (
    select_batch_source_documents,
)
from backend.app.services.signals.extraction_run_service import (
    ExtractionRunFailedError,
    get_latest_successful_run_ids_by_source,
    run_source_extraction,
)


def run_batch_source_extraction(
    *,
    db: Session,
    provider: LLMProvider,
    source_ids: list[int] | None = None,
) -> BatchExtractSourcesResponse:
    sources = select_batch_source_documents(db, source_ids)

    source_entries = [
        (source, source.id, source.title)
        for source in sources
    ]
    latest_successful_runs = get_latest_successful_run_ids_by_source(
        db,
        model_provider=provider.__class__.__name__,
    )
    results: list[BatchExtractionResult] = []

    for source, source_id, title in source_entries:
        successful_run_id = latest_successful_runs.get(source_id)

        if successful_run_id is not None:
            results.append(
                BatchExtractionResult(
                    source_id=source_id,
                    title=title,
                    status=BatchExtractionItemStatus.SKIPPED,
                    extraction_run_id=successful_run_id,
                    persisted_signal_count=0,
                    rejected_signal_count=0,
                )
            )
            continue

        try:
            outcome = run_source_extraction(
                db=db,
                source=source,
                provider=provider,
            )
        except ExtractionRunFailedError as exc:
            results.append(
                BatchExtractionResult(
                    source_id=source_id,
                    title=title,
                    status=BatchExtractionItemStatus.FAILED,
                    extraction_run_id=exc.run_id,
                    persisted_signal_count=0,
                    rejected_signal_count=0,
                    error_message=str(exc),
                )
            )
        # This is the per-source isolation boundary for unexpected failures.
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            results.append(
                BatchExtractionResult(
                    source_id=source_id,
                    title=title,
                    status=BatchExtractionItemStatus.FAILED,
                    extraction_run_id=None,
                    persisted_signal_count=0,
                    rejected_signal_count=0,
                    error_message=str(exc),
                )
            )
        else:
            results.append(
                BatchExtractionResult(
                    source_id=source_id,
                    title=title,
                    status=BatchExtractionItemStatus.SUCCESS,
                    extraction_run_id=outcome.run.id,
                    persisted_signal_count=(
                        outcome.persisted_signal_count
                    ),
                    rejected_signal_count=outcome.rejected_signal_count,
                )
            )

    succeeded = sum(
        result.status == BatchExtractionItemStatus.SUCCESS
        for result in results
    )
    failed = sum(
        result.status == BatchExtractionItemStatus.FAILED
        for result in results
    )
    skipped = sum(
        result.status == BatchExtractionItemStatus.SKIPPED
        for result in results
    )

    if failed == 0:
        batch_status = BatchOperationStatus.SUCCESS
    elif succeeded == 0:
        batch_status = BatchOperationStatus.FAILED
    else:
        batch_status = BatchOperationStatus.PARTIAL

    return BatchExtractSourcesResponse(
        status=batch_status,
        total=len(results),
        succeeded=succeeded,
        failed=failed,
        skipped=skipped,
        results=results,
    )
