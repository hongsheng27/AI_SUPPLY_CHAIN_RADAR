from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.models.company import Company
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.schemas.extracted_signal import ExtractedSignalCreate


def find_company_exact(
    db: Session,
    company_text: str | None,
) -> Company | None:
    if company_text is None:
        return None

    return db.scalar(
        select(Company).where(
            or_(
                Company.name == company_text,
                Company.name_en == company_text,
                Company.ticker == company_text,
            )
        )
    )


def find_node_exact(
    db: Session,
    node_text: str | None,
) -> SupplyChainNode | None:
    if node_text is None:
        return None

    return db.scalar(
        select(SupplyChainNode).where(SupplyChainNode.name == node_text)
    )


def map_signal_to_graph(
    db: Session,
    signal: ExtractedSignalCreate,
) -> tuple[Company | None, SupplyChainNode | None]:
    company = find_company_exact(db, signal.company)
    node = find_node_exact(db, signal.supply_chain_node)

    return (company, node)
