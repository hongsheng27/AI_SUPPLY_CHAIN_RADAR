from datetime import datetime

from sqlalchemy import JSON, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class PipelineRun(Base):
    """One run of a larger workflow, as the data model defines it (§8.2).

    Week 10 uses it as the ledger of a batch evidence mapping: one run per batch,
    with what it planned and what it judged kept in run_metadata (week-10.md
    §2.9). Integer keys like every other table here, where the data model says
    uuid.
    """

    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Such as thesis_evidence_mapping.
    run_type: Mapped[str]
    # One of RunStatus: pending, running, success, failed, cancelled. A plain
    # string, as ExtractionRun keeps its status.
    status: Mapped[str]
    started_at: Mapped[datetime | None] = mapped_column(nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(nullable=True)
    # The column is named metadata, as the data model has it; the attribute
    # cannot be, since Base.metadata is taken (DocumentChunk.chunk_metadata is
    # the same case). JSON does not notice a change made inside the dict, so
    # save a change by assigning a new dict.
    run_metadata: Mapped[dict | None] = mapped_column(
        "metadata",
        JSON,
        nullable=True,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )
