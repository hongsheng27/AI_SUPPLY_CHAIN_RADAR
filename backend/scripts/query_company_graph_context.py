import argparse

from sqlalchemy import or_, select

from backend.app.core.database import SessionLocal
from backend.app.models.company import Company
from backend.app.models.company_node_exposure import CompanyNodeExposure
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.models.supply_chain_node_relation import SupplyChainNodeRelation


def find_company(db, query: str) -> Company | None:
    return db.scalar(
        select(Company).where(
            or_(
                Company.name == query,
                Company.name_en == query,
                Company.ticker == query,
            )
        )
    )


def get_exposed_nodes(db, company: Company) -> list[tuple[SupplyChainNode, str]]:
    rows = db.execute(
        select(SupplyChainNode, CompanyNodeExposure.exposure_type)
        .join(
            CompanyNodeExposure,
            CompanyNodeExposure.node_id == SupplyChainNode.id,
        )
        .where(CompanyNodeExposure.company_id == company.id)
        .order_by(SupplyChainNode.name)
    ).all()

    return [(node, exposure_type) for node, exposure_type in rows]


def get_upstream_nodes(
    db,
    node_ids: list[int],
) -> list[tuple[SupplyChainNode, SupplyChainNode, str]]:
    rows = db.execute(
        select(
            SupplyChainNode,
            SupplyChainNodeRelation.to_node_id,
            SupplyChainNodeRelation.relation_type,
        )
        .join(
            SupplyChainNodeRelation,
            SupplyChainNodeRelation.from_node_id == SupplyChainNode.id,
        )
        .where(SupplyChainNodeRelation.to_node_id.in_(node_ids))
        .order_by(SupplyChainNode.name)
    ).all()

    exposed_node_by_id = {
        node.id: node
        for node in db.execute(
            select(SupplyChainNode).where(SupplyChainNode.id.in_(node_ids))
        ).scalars()
    }

    return [
        (from_node, exposed_node_by_id[to_node_id], relation_type)
        for from_node, to_node_id, relation_type in rows
    ]


def get_downstream_nodes(
    db,
    node_ids: list[int],
) -> list[tuple[SupplyChainNode, SupplyChainNode, str]]:
    rows = db.execute(
        select(
            SupplyChainNodeRelation.from_node_id,
            SupplyChainNode,
            SupplyChainNodeRelation.relation_type,
        )
        .join(
            SupplyChainNode,
            SupplyChainNodeRelation.to_node_id == SupplyChainNode.id,
        )
        .where(SupplyChainNodeRelation.from_node_id.in_(node_ids))
        .order_by(SupplyChainNode.name)
    ).all()

    exposed_node_by_id = {
        node.id: node
        for node in db.execute(
            select(SupplyChainNode).where(SupplyChainNode.id.in_(node_ids))
        ).scalars()
    }

    return [
        (exposed_node_by_id[from_node_id], to_node, relation_type)
        for from_node_id, to_node, relation_type in rows
    ]


def get_peer_companies(
    db,
    company: Company,
    node_ids: list[int],
) -> list[tuple[Company, SupplyChainNode, str]]:
    rows = db.execute(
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
            CompanyNodeExposure.node_id.in_(node_ids),
            Company.id != company.id,
        )
        .order_by(SupplyChainNode.name, Company.name)
    ).all()

    return [(peer, node, exposure_type) for peer, node, exposure_type in rows]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Query one company's supply-chain graph context."
    )
    parser.add_argument(
        "company",
        nargs="?",
        default="TSMC",
        help="Company name, English name, or ticker. Default: TSMC",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        company = find_company(db, args.company)

        if company is None:
            print(f"Company not found: {args.company}")
            return

        exposed_nodes = get_exposed_nodes(db, company)

        node_ids = [node.id for node, _ in exposed_nodes]

        print(f"Company: {company.name}")
        print(f"Ticker: {company.ticker}")
        print(f"Industry: {company.industry}")

        print("\nExposed nodes:")
        for node, exposure_type in exposed_nodes:
            print(f"- {node.name} [{exposure_type}]")

        print("\nUpstream nodes:")
        for from_node, to_node, relation_type in get_upstream_nodes(db, node_ids):
            print(f"- {from_node.name} -> {to_node.name} [{relation_type}]")
        print("\nDownstream nodes:")
        for from_node, to_node, relation_type in get_downstream_nodes(db, node_ids):
            print(f"- {from_node.name} -> {to_node.name} [{relation_type}]")

        print("\nCompanies sharing exposed nodes:")
        for peer, node, exposure_type in get_peer_companies(db, company, node_ids):
            print(f"- {peer.name} via {node.name} [{exposure_type}]")

    finally:
        db.close()


if __name__ == "__main__":
    main()
