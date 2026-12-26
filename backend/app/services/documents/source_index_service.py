from dataclasses import dataclass
from itertools import batched

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.source_document import SourceDocument
from backend.app.rag.chunking import build_indexed_text, chunk_text
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.schemas.source_detail import (
    SearchIndexStatus,
    SourceSearchIndexRead,
)

# Sized for the English corpus (R8): English runs 2.58 times the Chinese character
# count, so 2,000 characters with 250 of overlap hold about what the 800 and 100
# measured on the Chinese corpus in 9.7 did, and match the 205 chunks R8 built.
DEFAULT_CHUNK_SIZE = 2000
DEFAULT_CHUNK_OVERLAP = 250
# 16 passages are about 7,000 tokens. The provider's own default of 32 would be
# 14,000, and a free Voyage account, which allows 10,000 a minute, would refuse that
# every time.
PASSAGES_PER_REQUEST = 16


@dataclass(frozen=True)
class SourceIndexOutcome:
    status: SourceSearchIndexRead
    created_chunk_count: int
    newly_embedded_chunk_count: int
    embedding_provider: str
    embedding_model: str


def get_source_index_status(
    db: Session,
    source_id: int,
) -> SourceSearchIndexRead:
    chunk_count, embedded_chunk_count = db.execute(
        select(
            func.count(DocumentChunk.id),
            func.count(DocumentChunk.embedding),
        ).where(
            DocumentChunk.source_document_id == source_id,
        )
    ).one()

    if chunk_count == 0:
        status = SearchIndexStatus.NOT_INDEXED
    elif embedded_chunk_count == chunk_count:
        status = SearchIndexStatus.INDEXED
    else:
        status = SearchIndexStatus.PARTIAL

    return SourceSearchIndexRead(
        status=status,
        chunk_count=int(chunk_count),
        embedded_chunk_count=int(embedded_chunk_count),
    )


def index_source_document(
    *,
    db: Session,
    source: SourceDocument,
    provider: EmbeddingProvider,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> SourceIndexOutcome:
    chunks = db.scalars(
        select(DocumentChunk)
        .where(DocumentChunk.source_document_id == source.id)
        .order_by(DocumentChunk.chunk_index)
    ).all()

    created_chunk_count = 0

    if not chunks:
        contents = chunk_text(
            source.raw_text,
            chunk_size=chunk_size,
            overlap=overlap,
        )
        chunks = [
            DocumentChunk(
                source_document_id=source.id,
                content=content,
                indexed_text=build_indexed_text(source.title, content),
                chunk_index=chunk_index,
                chunk_metadata={
                    "source_type": source.source_type,
                    "published_at": source.published_at,
                },
            )
            for chunk_index, content in enumerate(contents)
        ]
        db.add_all(chunks)
        created_chunk_count = len(chunks)

    missing = [chunk for chunk in chunks if chunk.embedding is None]

    try:
        for chunk in chunks:
            # A chunk written before indexed_text existed has none until the
            # backfill runs; embedding its content keeps retrieval working
            # meanwhile, one generation behind rather than broken.
            if chunk.indexed_text is None:
                chunk.indexed_text = build_indexed_text(source.title, chunk.content)

        for batch in batched(missing, PASSAGES_PER_REQUEST):
            vectors = provider.embed_texts(
                [chunk.indexed_text for chunk in batch],
                input_type="document",
            )
            # A short reply is refused: a passage could get the vector of another.
            for chunk, vector in zip(batch, vectors, strict=True):
                chunk.embedding = vector

        # Only now, so that a document is never stored half embedded.
        db.commit()
    except Exception:
        db.rollback()
        raise

    status = get_source_index_status(db, source.id)

    return SourceIndexOutcome(
        status=status,
        created_chunk_count=created_chunk_count,
        newly_embedded_chunk_count=len(missing),
        embedding_provider=provider.__class__.__name__,
        embedding_model=getattr(provider, "model", "mock"),
    )
