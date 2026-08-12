from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class DocumentChunkVariant(Base):
    """An alternative index of the same corpus, for retrieval ablation.

    References source_documents rather than document_chunks because a variant may
    re-chunk: prefixing titles leaves the boundaries alone, while removing a
    leading paragraph before chunking shifts every boundary after it.
    """

    __tablename__ = "document_chunk_variants"
    __table_args__ = (
        UniqueConstraint(
            "variant_name",
            "source_document_id",
            "chunk_index",
            name="uq_document_chunk_variants_identity",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    variant_name: Mapped[str] = mapped_column(index=True)
    source_document_id: Mapped[int] = mapped_column(ForeignKey("source_documents.id"))
    chunk_index: Mapped[int]
    # BM25 reads the text and dense retrieval reads the vector, so both are stored.
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
