from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base

if TYPE_CHECKING:
    from backend.app.models.extracted_signal import ExtractedSignal
    from backend.app.models.source_document import SourceDocument


class ExtractionRun(Base):
    __tablename__ = "extraction_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_document_id: Mapped[int] = mapped_column(ForeignKey("source_documents.id"))
    source_document: Mapped["SourceDocument"] = relationship(
        back_populates="extraction_runs"
    )

    model_provider: Mapped[str]
    prompt_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("prompt_versions.id"),
        nullable=True,
    )
    model_name: Mapped[str]
    input_token_count: Mapped[int | None] = mapped_column(nullable=True)
    output_token_count: Mapped[int | None] = mapped_column(nullable=True)
    # Which segmentation this run read. A signal count is stated against a
    # division of the document, so the run records it. Null for runs that
    # predate segmentation and read whole documents.
    segmentation_version: Mapped[str | None] = mapped_column(nullable=True)
    # exact or resolved. Recorded rather than inferred from the code at the time:
    # an earlier run was labelled "exact match" while its code had quietly gained
    # normalization.
    company_mapping_mode: Mapped[str | None] = mapped_column(nullable=True)
    status: Mapped[str]
    raw_output: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(nullable=True)

    extracted_signals: Mapped[list["ExtractedSignal"]] = relationship(
        back_populates="extraction_run"
    )

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )
