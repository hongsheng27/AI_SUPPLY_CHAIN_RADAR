"""A company's neighbours in the graph: its nodes, what feeds them, and its peers.

Read by Ask, which searches with the node names and shows all of it to the model
and on the page, and by the thesis agent's graph_neighbors tool.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Company
from backend.app.models.company_node_exposure import CompanyNodeExposure
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.models.supply_chain_node_relation import SupplyChainNodeRelation
from backend.app.schemas.ask import GraphContextItem, GraphContextKind


def english_name(company: Company) -> str:
    """The name to show in English text. Many companies are stored under a
    Chinese name, with the English one beside it."""

    return company.name_en or company.name


def expand_graph_context(
    db: Session,
    company: Company,
    *,
    english_names: bool = False,
) -> list[GraphContextItem]:
    """The company, its nodes, the nodes next to those, and its peers.

    english_names is for Ask, whose text is English. The agent leaves it off:
    its other tools answer with the stored names, and a company that went by two
    names in one conversation would look like two companies.
    """

    def name_of(any_company: Company) -> str:
        return english_name(any_company) if english_names else any_company.name

    company_name = name_of(company)

    graph_context: list[GraphContextItem] = [
        GraphContextItem(
            kind=GraphContextKind.DETECTED_COMPANY,
            name=company_name,
            relationship="question subject",
        )
    ]

    exposed_rows = db.execute(
        select(SupplyChainNode, CompanyNodeExposure.exposure_type)
        .join(
            CompanyNodeExposure,
            CompanyNodeExposure.node_id == SupplyChainNode.id,
        )
        .where(CompanyNodeExposure.company_id == company.id)
        .order_by(SupplyChainNode.name)
    ).all()

    exposed_node_ids = [node.id for node, _ in exposed_rows]

    for node, exposure_type in exposed_rows:
        graph_context.append(
            GraphContextItem(
                kind=GraphContextKind.EXPOSED_NODE,
                name=node.name,
                relationship=f"{company_name} -> {node.name} [{exposure_type}]",
            )
        )
    if not exposed_node_ids:
        return graph_context

    upstream_rows = db.execute(
        select(
            SupplyChainNode,
            SupplyChainNodeRelation.to_node_id,
            SupplyChainNodeRelation.relation_type,
        )
        .join(
            SupplyChainNodeRelation,
            SupplyChainNodeRelation.from_node_id == SupplyChainNode.id,
        )
        .where(SupplyChainNodeRelation.to_node_id.in_(exposed_node_ids))
        .order_by(SupplyChainNode.name)
    ).all()

    exposed_node_by_id = {node.id: node for node, _ in exposed_rows}

    for upstream_node, to_node_id, relation_type in upstream_rows:
        exposed_node = exposed_node_by_id[to_node_id]
        graph_context.append(
            GraphContextItem(
                kind=GraphContextKind.UPSTREAM_NODE,
                name=upstream_node.name,
                relationship=(
                    f"{upstream_node.name} -> {exposed_node.name} [{relation_type}]"
                ),
            )
        )

    downstream_rows = db.execute(
        select(
            SupplyChainNodeRelation.from_node_id,
            SupplyChainNode,
            SupplyChainNodeRelation.relation_type,
        )
        .join(
            SupplyChainNode,
            SupplyChainNodeRelation.to_node_id == SupplyChainNode.id,
        )
        .where(SupplyChainNodeRelation.from_node_id.in_(exposed_node_ids))
        .order_by(SupplyChainNode.name)
    ).all()

    for from_node_id, downstream_node, relation_type in downstream_rows:
        exposed_node = exposed_node_by_id[from_node_id]
        graph_context.append(
            GraphContextItem(
                kind=GraphContextKind.DOWNSTREAM_NODE,
                name=downstream_node.name,
                relationship=(
                    f"{exposed_node.name} -> {downstream_node.name} [{relation_type}]"
                ),
            )
        )

    peer_rows = db.execute(
        select(Company, SupplyChainNode, CompanyNodeExposure.exposure_type)
        .join(
            CompanyNodeExposure,
            CompanyNodeExposure.company_id == Company.id,
        )
        .join(
            SupplyChainNode,
            SupplyChainNode.id == CompanyNodeExposure.node_id,
        )
        .where(
            CompanyNodeExposure.node_id.in_(exposed_node_ids),
            Company.id != company.id,
        )
        .order_by(SupplyChainNode.name, Company.name)
    ).all()

    for peer_company, node, exposure_type in peer_rows:
        peer_name = name_of(peer_company)
        graph_context.append(
            GraphContextItem(
                kind=GraphContextKind.PEER_COMPANY,
                name=peer_name,
                relationship=(
                    f"{peer_name} shares {node.name} "
                    f"with {company_name} [{exposure_type}]"
                ),
            )
        )

    return graph_context
