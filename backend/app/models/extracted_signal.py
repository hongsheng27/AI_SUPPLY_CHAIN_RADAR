from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base

if TYPE_CHECKING:
    from backend.app.models.extraction_run import ExtractionRun
    from backend.app.models.source_document import SourceDocument


class ExtractedSignal(Base):
    __tablename__ = "extracted_signals"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_document_id: Mapped[int] = mapped_column(
        ForeignKey("source_documents.id")
    )
    source_document: Mapped["SourceDocument"] = relationship(
        back_populates="extracted_signals"
    )
    extraction_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("extraction_runs.id"),
        nullable=True,
    )
    extraction_run: Mapped["ExtractionRun | None"] = relationship(
        back_populates="extracted_signals"
    )
    # Which unit of the document this came from. Null for signals
    # extracted before the document was segmented, when a signal could
    # only point at the whole report.
    segment_id: Mapped[int | None] = mapped_column(
        ForeignKey("document_segments.id"),
        nullable=True,
    )
    company_id: Mapped[int | None] = mapped_column(
        ForeignKey("companies.id"),
        nullable=True,
    )
    node_id: Mapped[int | None] = mapped_column(
        ForeignKey("supply_chain_nodes.id"),
        nullable=True,
    )
    company: Mapped[str | None] = mapped_column(nullable=True)
    supply_chain_node: Mapped[str | None] = mapped_column(nullable=True)
    signal_type: Mapped[str]
    sentiment: Mapped[str]
    summary: Mapped[str]
    confidence_level: Mapped[str]
    evidence_level: Mapped[str]
    evidence_directness: Mapped[str]
    salience: Mapped[str]
    time_horizon: Mapped[str]
    evidence_text: Mapped[str | None] = mapped_column(nullable=True)
