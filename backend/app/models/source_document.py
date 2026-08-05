from typing import TYPE_CHECKING

from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base

if TYPE_CHECKING:
    from backend.app.models.document_chunk import DocumentChunk
    from backend.app.models.extracted_signal import ExtractedSignal
    from backend.app.models.extraction_run import ExtractionRun


class SourceDocument(Base):
    __tablename__ = "source_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    source_name: Mapped[str | None] = mapped_column(nullable=True)
    source_type: Mapped[str]
    url: Mapped[str | None] = mapped_column(nullable=True)
    published_at: Mapped[str | None] = mapped_column(nullable=True)
    retrieved_at: Mapped[str | None] = mapped_column(nullable=True)
    language: Mapped[str] = mapped_column(
        default="unknown",
        server_default="unknown",
    )
    region: Mapped[str] = mapped_column(
        default="unknown",
        server_default="unknown",
    )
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
