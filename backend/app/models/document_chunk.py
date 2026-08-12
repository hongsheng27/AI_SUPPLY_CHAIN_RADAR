from datetime import datetime
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base

if TYPE_CHECKING:
    from backend.app.models.source_document import SourceDocument


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        Index(
            "document_chunks_embedding_hnsw_idx",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_document_id: Mapped[int] = mapped_column(ForeignKey("source_documents.id"))
    source_document: Mapped["SourceDocument"] = relationship(
        back_populates="document_chunks"
    )
    # The text a citation quotes: a raw slice of the source, nothing added.
    content: Mapped[str] = mapped_column(Text)
    # The text retrieval searches: content with the document title prefixed, so a
    # question phrased around a title can reach the chunk at all. Both the
    # embedding and the lexical index are built from this, never from content.
    # Nullable only until backfilled; retrieval falls back to content.
    indexed_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    chunk_index: Mapped[int]
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1024), nullable=True)
    chunk_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
