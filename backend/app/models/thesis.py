from datetime import datetime

from sqlalchemy import ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class InvestmentThesis(Base):
    __tablename__ = "investment_theses"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    related_node_id: Mapped[int | None] = mapped_column(
        ForeignKey("supply_chain_nodes.id"),
        nullable=True,
    )
    raw_narrative: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        default="draft",
        server_default="draft",
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )


class ThesisAssumption(Base):
    __tablename__ = "thesis_assumptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    thesis_id: Mapped[int] = mapped_column(
        ForeignKey("investment_theses.id"),
    )
    description: Mapped[str] = mapped_column(Text)
    related_node_id: Mapped[int | None] = mapped_column(
        ForeignKey("supply_chain_nodes.id"),
        nullable=True,
    )
    importance: Mapped[str] = mapped_column(
        default="medium",
        server_default="medium",
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )


class ThesisImpact(Base):
    __tablename__ = "thesis_impacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    thesis_id: Mapped[int] = mapped_column(
        ForeignKey("investment_theses.id"),
    )
    assumption_id: Mapped[int | None] = mapped_column(
        ForeignKey("thesis_assumptions.id"),
        nullable=True,
    )
    signal_id: Mapped[int] = mapped_column(
        ForeignKey("extracted_signals.id"),
    )
    impact: Mapped[str]
    impact_weight: Mapped[str]
    graph_distance: Mapped[str] = mapped_column(
        default="unclear",
        server_default="unclear",
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_level: Mapped[str | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )
