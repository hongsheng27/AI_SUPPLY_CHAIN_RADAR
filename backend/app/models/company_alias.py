from datetime import datetime

from sqlalchemy import ForeignKey, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class CompanyAlias(Base):
    """A surface form the corpus uses for a company the graph names otherwise.

    source is the point of the table, not decoration. An alias taken from model
    output would let one extraction mistake become permanent ground truth, so every
    row must be checkable without trusting the model that surfaced the need for it.
    """

    __tablename__ = "company_aliases"
    __table_args__ = (
        UniqueConstraint("normalized_alias", name="uq_company_aliases_normalized"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    alias: Mapped[str]
    # Stored rather than computed per query, so lookup is one indexed comparison.
    normalized_alias: Mapped[str]
    source: Mapped[str]
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
