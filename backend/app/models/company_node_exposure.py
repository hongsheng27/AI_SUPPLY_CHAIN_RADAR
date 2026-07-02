from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy import func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class CompanyNodeExposure(Base):
    __tablename__ = "company_node_exposures"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    node_id: Mapped[int] = mapped_column(ForeignKey("supply_chain_nodes.id"))
    exposure_type: Mapped[str]
    description: Mapped[str | None] = mapped_column(nullable=True)
    confidence_level: Mapped[str | None] = mapped_column(nullable=True)
    evidence_text: Mapped[str | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )
