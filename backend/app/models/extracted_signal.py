from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base


class ExtractedSignal(Base):
    __tablename__ = "extracted_signals"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_document_id: Mapped[int] = mapped_column(
        ForeignKey("source_documents.id")
    )
    source_document: Mapped["SourceDocument"] = relationship(
        back_populates="extracted_signals"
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

