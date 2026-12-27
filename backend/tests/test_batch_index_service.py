from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.source_document import SourceDocument
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.services.documents.batch_index_service import (
    run_batch_source_indexing,
)
from backend.app.services.documents.batch_source_selection_service import (
    SourceDocumentsNotFoundError,
)


class SelectiveEmbeddingProvider(EmbeddingProvider):
    model = "mock-selective"

    def embed_text(
        self,
        text: str,
        *,
        input_type: str,
    ) -> list[float]:
        if "FAIL THIS SOURCE" in text:
            raise RuntimeError("Selective embedding failure.")

        return [0.1] * 1024


def test_batch_indexing_skips_isolates_failure_and_continues() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SourceDocument.__table__,
            DocumentChunk.__table__,
        ],
    )

    with Session(engine) as db:
        db.add_all(
            [
                SourceDocument(
                    id=1,
                    title="Already indexed",
                    source_type="industry_report",
                    raw_text="Previously indexed text.",
                ),
                SourceDocument(
                    id=2,
                    title="First success",
                    source_type="industry_report",
                    raw_text="First successful source.",
                ),
                SourceDocument(
                    id=3,
                    title="Expected failure",
                    source_type="industry_report",
                    raw_text="FAIL THIS SOURCE",
                ),
                SourceDocument(
                    id=4,
                    title="Success after failure",
                    source_type="industry_report",
                    raw_text="This source must still run.",
                ),
            ]
        )
        db.flush()
        db.add(
            DocumentChunk(
                source_document_id=1,
                content="Previously indexed text.",
                chunk_index=0,
                embedding=[0.1] * 1024,
            )
        )
        db.commit()

        response = run_batch_source_indexing(
            db=db,
            provider=SelectiveEmbeddingProvider(),
        )

        persisted_chunks = db.scalars(
            select(DocumentChunk).order_by(DocumentChunk.source_document_id)
        ).all()

    assert response.status == "partial"
    assert response.total == 4
    assert response.succeeded == 2
    assert response.failed == 1
    assert response.skipped == 1
    assert [result.status for result in response.results] == [
        "skipped",
        "success",
        "failed",
        "success",
    ]
    assert response.results[0].embedding_provider is None
    assert response.results[2].error_message == (
        "Selective embedding failure."
    )
    assert {chunk.source_document_id for chunk in persisted_chunks} == {
        1,
        2,
        4,
    }
    engine.dispose()


def test_batch_indexing_only_processes_requested_sources_in_request_order(
) -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SourceDocument.__table__,
            DocumentChunk.__table__,
        ],
    )

    with Session(engine) as db:
        db.add_all(
            [
                SourceDocument(
                    id=1,
                    title="Not selected",
                    source_type="industry_report",
                    raw_text="Do not index this source.",
                ),
                SourceDocument(
                    id=2,
                    title="Selected second",
                    source_type="industry_report",
                    raw_text="Index this source second.",
                ),
                SourceDocument(
                    id=3,
                    title="Selected first",
                    source_type="industry_report",
                    raw_text="Index this source first.",
                ),
            ]
        )
        db.commit()

        response = run_batch_source_indexing(
            db=db,
            provider=SelectiveEmbeddingProvider(),
            source_ids=[3, 2],
        )

        persisted_source_ids = set(
            db.scalars(select(DocumentChunk.source_document_id)).all()
        )

    assert response.total == 2
    assert [result.source_id for result in response.results] == [3, 2]
    assert persisted_source_ids == {2, 3}
    engine.dispose()


def test_batch_indexing_rejects_missing_sources_before_processing() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SourceDocument.__table__,
            DocumentChunk.__table__,
        ],
    )

    with Session(engine) as db:
        db.add(
            SourceDocument(
                id=1,
                title="Existing source",
                source_type="industry_report",
                raw_text="Existing text.",
            )
        )
        db.commit()

        try:
            run_batch_source_indexing(
                db=db,
                provider=SelectiveEmbeddingProvider(),
                source_ids=[1, 999],
            )
        except SourceDocumentsNotFoundError as exc:
            assert exc.source_ids == [999]
        else:
            raise AssertionError("Expected missing sources to be rejected.")

        assert db.scalar(select(DocumentChunk.id)) is None

    engine.dispose()
