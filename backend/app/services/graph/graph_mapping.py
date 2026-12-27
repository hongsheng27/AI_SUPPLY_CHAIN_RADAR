from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.models.company import Company
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.schemas.extracted_signal import ExtractedSignalCreate
from backend.app.services.graph.entity_resolution import CompanyResolver


def find_company_exact(
    db: Session,
    company_text: str | None,
) -> Company | None:
    """Exact match on the three name columns, and nothing else.

    Kept alongside resolution rather than replaced by it. A figure measured under
    exact matching has to stay reproducible, and the earlier prompt work produced a
    run recorded as "exact match" whose code had quietly gained normalization --
    because the behaviour was hardcoded rather than chosen by the caller.
    """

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
    *,
    resolver: CompanyResolver | None = None,
) -> tuple[Company | None, SupplyChainNode | None]:
    """Attach a signal to the graph.

    Pass a resolver to match aliases, bracketed tickers and spacing; omit it for
    exact matching. Which one ran is a property of the caller, so a measurement can
    state it instead of inferring it from the code at the time.
    """

    company = (
        resolver.resolve(signal.company)
        if resolver is not None
        else find_company_exact(db, signal.company)
    )
    node = find_node_exact(db, signal.supply_chain_node)

    return (company, node)
