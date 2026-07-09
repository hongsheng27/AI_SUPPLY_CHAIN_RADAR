from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base


class SourceDocument(Base):
    __tablename__ = "source_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    source_type: Mapped[str]
    url: Mapped[str | None] = mapped_column(nullable=True)
    published_at: Mapped[str | None] = mapped_column(nullable=True)
    raw_text: Mapped[str]
    extraction_runs: Mapped[list["ExtractionRun"]] = relationship(
        back_populates="source_document"
    )
    extracted_signals: Mapped[list["ExtractedSignal"]] = relationship(
        back_populates="source_document"
    )
    document_chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="source_document"
    )
