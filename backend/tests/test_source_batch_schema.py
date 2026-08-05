import pytest
from pydantic import ValidationError

from backend.app.schemas.source_batch import (
    BatchExtractionResult,
    BatchExtractSourcesRequest,
    BatchExtractSourcesResponse,
    BatchIndexResult,
    BatchIndexSourcesRequest,
    BatchIndexSourcesResponse,
)


def test_batch_extract_request_accepts_unique_positive_source_ids() -> None:
    request = BatchExtractSourcesRequest(source_ids=[9, 3, 12])

    assert request.source_ids == [9, 3, 12]


@pytest.mark.parametrize(
    "source_ids",
    [[], [1, 1], [0], [-1]],
)
def test_batch_extract_request_rejects_invalid_source_ids(
    source_ids: list[int],
) -> None:
    with pytest.raises(ValidationError):
        BatchExtractSourcesRequest(source_ids=source_ids)


def test_batch_index_request_uses_the_same_source_selection_validation() -> None:
    request = BatchIndexSourcesRequest(source_ids=[12, 9])

    assert request.source_ids == [12, 9]

    with pytest.raises(ValidationError):
        BatchIndexSourcesRequest(source_ids=[12, 12])


def test_batch_extract_response_accepts_enum_statuses() -> None:
    response = BatchExtractSourcesResponse(
        status="partial",
        total=3,
        succeeded=1,
        failed=1,
        skipped=1,
        results=[
            BatchExtractionResult(
                source_id=1,
                title="Report A",
                status="success",
                extraction_run_id=10,
                persisted_signal_count=3,
                rejected_signal_count=1,
            ),
            BatchExtractionResult(
                source_id=2,
                title="Report B",
                status="failed",
                extraction_run_id=11,
                persisted_signal_count=0,
                rejected_signal_count=0,
                error_message="Provider request failed",
            ),
            BatchExtractionResult(
                source_id=3,
                title="Report C",
                status="skipped",
                extraction_run_id=8,
                persisted_signal_count=0,
                rejected_signal_count=0,
            ),
        ],
    )

    assert response.status == "partial"
    assert response.results[2].status == "skipped"


def test_batch_extract_result_rejects_unknown_status() -> None:
    with pytest.raises(ValidationError):
        BatchExtractionResult(
            source_id=1,
            title="Report A",
            status="completed",
            persisted_signal_count=0,
            rejected_signal_count=0,
        )


def test_batch_index_response_accepts_enum_statuses() -> None:
    response = BatchIndexSourcesResponse(
        status="partial",
        total=3,
        succeeded=1,
        failed=1,
        skipped=1,
        results=[
            BatchIndexResult(
                source_id=1,
                title="Report A",
                status="success",
                chunk_count=2,
                embedded_chunk_count=2,
                created_chunk_count=2,
                newly_embedded_chunk_count=2,
                embedding_provider="MockEmbeddingProvider",
                embedding_model="mock",
            ),
            BatchIndexResult(
                source_id=2,
                title="Report B",
                status="failed",
                chunk_count=0,
                embedded_chunk_count=0,
                created_chunk_count=0,
                newly_embedded_chunk_count=0,
                embedding_provider="MockEmbeddingProvider",
                embedding_model="mock",
                error_message="Embedding provider failed",
            ),
            BatchIndexResult(
                source_id=3,
                title="Report C",
                status="skipped",
                chunk_count=3,
                embedded_chunk_count=3,
                created_chunk_count=0,
                newly_embedded_chunk_count=0,
            ),
        ],
    )

    assert response.status == "partial"
    assert response.results[2].status == "skipped"
    assert response.results[2].embedding_provider is None


def test_batch_index_result_rejects_unknown_status() -> None:
    with pytest.raises(ValidationError):
        BatchIndexResult(
            source_id=1,
            title="Report A",
            status="completed",
            chunk_count=0,
            embedded_chunk_count=0,
            created_chunk_count=0,
            newly_embedded_chunk_count=0,
        )
