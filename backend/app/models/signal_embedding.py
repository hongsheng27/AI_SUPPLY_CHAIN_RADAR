from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class SignalEmbedding(Base):
    """A signal summary's vector, kept so opening a mapping run reads it back
    instead of embedding every summary again (week-10.md §2.5).

    One row per signal and model, since vectors from two models do not compare.
    summary_sha256 is the hash of the summary the vector was made from: a
    summary edited since no longer matches, so it is embedded again and its
    row overwritten.
    """

    __tablename__ = "signal_embeddings"

    signal_id: Mapped[int] = mapped_column(
        ForeignKey("extracted_signals.id", ondelete="CASCADE"),
        primary_key=True,
    )
    model: Mapped[str] = mapped_column(primary_key=True)
    summary_sha256: Mapped[str]
    # No fixed dimension: the model column says which space a vector is in,
    # and the semantic channel scores in Python, so no index needs one.
    embedding: Mapped[list[float]] = mapped_column(Vector())
    embedded_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )
