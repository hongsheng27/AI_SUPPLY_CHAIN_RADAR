from datetime import datetime

from sqlalchemy import ForeignKey, Index, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class DocumentSegment(Base):
    """One unit of a document for extraction, and who it is about.

    Derived from source_documents.raw_text and never authoritative: only offsets
    and an anchor are stored, so the corpus keeps exactly one copy. Grounding
    checks cited evidence against raw_text by exact substring, and a stored
    paraphrase of the text would quietly change what "verbatim" refers to.
    """

    __tablename__ = "document_segments"
    __table_args__ = (
        UniqueConstraint(
            "segmentation_version",
            "source_document_id",
            "segment_index",
            name="uq_document_segments_identity",
        ),
        Index(
            "ix_document_segments_version_document",
            "segmentation_version",
            "source_document_id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Golden cases are labelled against particular segments and extraction runs
    # read them, so a measurement is stated against a segmentation. Re-segmenting
    # opens a new version rather than moving rows a number already depends on.
    segmentation_version: Mapped[str]
    source_document_id: Mapped[int] = mapped_column(ForeignKey("source_documents.id"))
    segment_index: Mapped[int]
    # The opening characters, verbatim. Asserted against raw_text on read so a
    # corpus edit fails loudly instead of shifting what is measured.
    anchor: Mapped[str] = mapped_column(Text)
    start_offset: Mapped[int]
    end_offset: Mapped[int]
    # The company as the document writes it, which may be a name the graph does
    # not hold; the resolved id is separate so an unresolvable name is still kept.
    subject: Mapped[str | None] = mapped_column(nullable=True)
    subject_company_id: Mapped[int | None] = mapped_column(
        ForeignKey("companies.id"),
        nullable=True,
    )
    prompt_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("prompt_versions.id"),
        nullable=True,
    )
    model_name: Mapped[str | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
