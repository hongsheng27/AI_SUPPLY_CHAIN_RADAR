"""Indexing one document: its passages are embedded several at a time, or none is."""

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.source_document import SourceDocument
from backend.app.rag.embeddings import EmbeddingInputType, MockEmbeddingProvider
from backend.app.services.documents.source_index_service import (
    PASSAGES_PER_REQUEST,
    SourceIndexOutcome,
    index_source_document,
)


class RecordingProvider(MockEmbeddingProvider):
    """Keeps the texts of every request it is sent."""

    def __init__(self) -> None:
        super().__init__(dimensions=1024)
        self.requests: list[list[str]] = []

    def embed_texts(
        self,
        texts: list[str],
        *,
        input_type: EmbeddingInputType | None = None,
    ) -> list[list[float]]:
        self.requests.append(texts)

        return super().embed_texts(texts, input_type=input_type)


class RefusesTheSecondRequest(RecordingProvider):
    def embed_texts(self, texts: list[str], **options) -> list[list[float]]:
        if self.requests:
            raise RuntimeError("The embedding service refused.")

        return super().embed_texts(texts, **options)


class LeavesOneOut(RecordingProvider):
    def embed_texts(self, texts: list[str], **options) -> list[list[float]]:
        return super().embed_texts(texts, **options)[1:]


@pytest.fixture
def db() -> Generator[Session]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


def add_document(db: Session, passages: int) -> SourceDocument:
    # Ten characters each, which is the size index() cuts at.
    text = "".join(f"passage{number:03}" for number in range(passages))
    source = SourceDocument(title="Added", source_type="other", raw_text=text)
    db.add(source)
    db.commit()

    return source


def index(
    db: Session, source: SourceDocument, provider: RecordingProvider
) -> SourceIndexOutcome:
    return index_source_document(
        db=db, source=source, provider=provider, chunk_size=10, overlap=0
    )


def stored_chunks(db: Session) -> list[DocumentChunk]:
    return list(db.scalars(select(DocumentChunk).order_by(DocumentChunk.chunk_index)))


def test_passages_are_sent_together_and_each_gets_its_own_vector(db: Session) -> None:
    passages = 2 * PASSAGES_PER_REQUEST + 3
    source = add_document(db, passages)
    provider = RecordingProvider()

    outcome = index(db, source, provider)

    assert [len(texts) for texts in provider.requests] == [
        PASSAGES_PER_REQUEST,
        PASSAGES_PER_REQUEST,
        3,
    ]
    assert outcome.newly_embedded_chunk_count == passages
    chunks = stored_chunks(db)
    assert len(chunks) == passages
    for chunk in chunks:
        own = provider.embed_text(chunk.indexed_text, input_type="document")
        assert list(chunk.embedding) == pytest.approx(own, abs=1e-6)


@pytest.mark.parametrize("provider", [RefusesTheSecondRequest, LeavesOneOut])
def test_nothing_is_stored_unless_every_passage_was_embedded(
    db: Session, provider: type[RecordingProvider]
) -> None:
    source = add_document(db, PASSAGES_PER_REQUEST + 1)

    with pytest.raises((RuntimeError, ValueError)):
        index(db, source, provider())

    assert stored_chunks(db) == []


def test_only_passages_without_a_vector_are_sent(db: Session) -> None:
    source = add_document(db, 3)
    index(db, source, RecordingProvider())
    without_vector = stored_chunks(db)[1]
    without_vector.embedding = None
    db.commit()
    provider = RecordingProvider()

    outcome = index(db, source, provider)

    assert provider.requests == [[without_vector.indexed_text]]
    assert outcome.newly_embedded_chunk_count == 1

    # All of them have one now, so the provider is not asked again.
    index(db, source, provider)

    assert len(provider.requests) == 1
