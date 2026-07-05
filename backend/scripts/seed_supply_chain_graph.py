from backend.app.core.database import SessionLocal
from backend.app.models.company import Company
from backend.app.models.supply_chain_node import SupplyChainNode
from sqlalchemy import select
from backend.app.models.company_node_exposure import CompanyNodeExposure
from backend.app.models.supply_chain_node_relation import SupplyChainNodeRelation


COMPANIES = [
    {
        "ticker": "2330",
        "exchange": "TWSE",
        "name": "TSMC",
        "name_en": "Taiwan Semiconductor Manufacturing Company",
        "country": "Taiwan",
        "industry": "Semiconductors",
        "description": "Leading foundry with advanced node and advanced packaging exposure.",
        "website": "https://www.tsmc.com",
    },
    {
        "ticker": "3711",
        "exchange": "TWSE",
        "name": "ASE",
        "name_en": "ASE Technology Holding",
        "country": "Taiwan",
        "industry": "Semiconductor Packaging and Testing",
        "description": "OSAT company exposed to advanced packaging demand.",
        "website": "https://www.aseglobal.com",
    },
    {
        "ticker": "3037",
        "exchange": "TWSE",
        "name": "欣興",
        "name_en": "Unimicron Technology",
        "country": "Taiwan",
        "industry": "PCB and IC Substrate",
        "description": "PCB and substrate supplier with ABF substrate exposure.",
        "website": "https://www.unimicron.com",
    },
    {
        "ticker": "2368",
        "exchange": "TWSE",
        "name": "Gold Circuit",
        "name_en": "Gold Circuit Electronics",
        "country": "Taiwan",
        "industry": "PCB",
        "description": "PCB supplier exposed to AI server demand.",
        "website": "https://www.gce.com.tw",
    },
    {
        "ticker": "3044",
        "exchange": "TWSE",
        "name": "Tripod",
        "name_en": "Tripod Technology",
        "country": "Taiwan",
        "industry": "PCB",
        "description": "PCB manufacturer with exposure to electronics and server supply chains.",
        "website": "https://www.tripod-tech.com",
    },
    {
        "ticker": "2383",
        "exchange": "TWSE",
        "name": "Elite Material",
        "name_en": "Elite Material",
        "country": "Taiwan",
        "industry": "CCL",
        "description": "Copper-clad laminate supplier exposed to high-end PCB demand.",
        "website": "https://www.emctw.com",
    },
    {
        "ticker": "6669",
        "exchange": "TWSE",
        "name": "Wiwynn",
        "name_en": "Wiwynn",
        "country": "Taiwan",
        "industry": "AI Server ODM",
        "description": "Cloud and AI server ODM exposed to hyperscaler infrastructure demand.",
        "website": "https://www.wiwynn.com",
    },
    {
        "ticker": "2382",
        "exchange": "TWSE",
        "name": "Quanta",
        "name_en": "Quanta Computer",
        "country": "Taiwan",
        "industry": "Server ODM",
        "description": "ODM company with AI server exposure.",
        "website": "https://www.quantatw.com",
    },
    {
        "ticker": "2308",
        "exchange": "TWSE",
        "name": "Delta",
        "name_en": "Delta Electronics",
        "country": "Taiwan",
        "industry": "Power and Thermal Management",
        "description": "Power and thermal management supplier exposed to data center demand.",
        "website": "https://www.deltaww.com",
    },
    # Temporary curated seed data for testing the 2493/Yang Po article.
    # Longer term, these Chinese/English aliases should move into a CompanyAlias table.
    {
        "ticker": "2493",
        "exchange": "TWSE",
        "name": "揚博",
        "name_en": "Yang Po",
        "country": "Taiwan",
        "industry": "PCB and substrate wet process equipment",
        "description": "Wet process equipment supplier for PCB and substrate manufacturing.",
        "website": None,
    },
    {
        "ticker": "300476",
        "exchange": "SZSE",
        "name": "勝宏",
        "name_en": "Victory Giant Technology",
        "country": "China",
        "industry": "PCB",
        "description": "PCB manufacturer mentioned as expanding AI server board capacity.",
        "website": None,
    },
    {
        "ticker": "603228",
        "exchange": "SSE",
        "name": "景旺",
        "name_en": "Kinwong Electronic",
        "country": "China",
        "industry": "PCB",
        "description": "PCB manufacturer mentioned as expanding capital expenditure.",
        "website": None,
    },
    {
        "ticker": "002916",
        "exchange": "SZSE",
        "name": "深南電路",
        "name_en": "Shennan Circuits",
        "country": "China",
        "industry": "PCB and IC substrate",
        "description": "PCB and substrate manufacturer mentioned as expanding capital expenditure.",
        "website": None,
    },
    {
        "ticker": "4958",
        "exchange": "TWSE",
        "name": "臻鼎-KY",
        "name_en": "Zhen Ding Technology",
        "country": "Taiwan",
        "industry": "PCB and IC substrate",
        "description": "PCB and substrate manufacturer with AI server board and ABF substrate exposure.",
        "website": None,
    },
    {
        "ticker": "2313",
        "exchange": "TWSE",
        "name": "華通",
        "name_en": "Compeq Manufacturing",
        "country": "Taiwan",
        "industry": "PCB",
        "description": "PCB manufacturer mentioned among Yang Po wet process equipment customers.",
        "website": None,
    },
    {
        "ticker": "4062",
        "exchange": "TSE",
        "name": "Ibiden",
        "name_en": "Ibiden",
        "country": "Japan",
        "industry": "IC substrate",
        "description": "ABF substrate supplier exposed to AI chip substrate demand.",
        "website": None,
    },
    {
        "ticker": "8046",
        "exchange": "TWSE",
        "name": "南電",
        "name_en": "Nan Ya PCB",
        "country": "Taiwan",
        "industry": "IC substrate and PCB",
        "description": "IC substrate and PCB supplier exposed to ABF substrate demand.",
        "website": None,
    },
    {
        "ticker": "3189",
        "exchange": "TWSE",
        "name": "景碩",
        "name_en": "Kinsus Interconnect Technology",
        "country": "Taiwan",
        "industry": "IC substrate",
        "description": "IC substrate supplier exposed to ABF substrate demand.",
        "website": None,
    },
]


NODES = [
    {
        "name": "CSP Capex",
        "category": "demand",
        "description": "Cloud service provider capital spending on AI infrastructure.",
    },
    {
        "name": "AI Chip Demand",
        "category": "demand",
        "description": "Demand for GPUs, accelerators, and related AI compute chips.",
    },
    {
        "name": "Advanced Node",
        "category": "semiconductor",
        "description": "Leading-edge semiconductor manufacturing nodes used for AI chips.",
    },
    {
        "name": "CoWoS / Advanced Packaging",
        "category": "packaging",
        "description": "Advanced packaging capacity and technology for AI accelerators.",
    },
    {
        "name": "HBM",
        "category": "memory",
        "description": "High bandwidth memory used in AI accelerators.",
    },
    {
        "name": "ABF Substrate",
        "category": "substrate",
        "description": "High-end IC substrate used in advanced packages.",
    },
    {
        "name": "PCB / CCL",
        "category": "pcb",
        "description": "Printed circuit boards and copper-clad laminate for AI servers.",
    },
    {
        "name": "AI Server ODM",
        "category": "system",
        "description": "Original design manufacturers building AI servers.",
    },
    {
        "name": "Power / Cooling",
        "category": "infrastructure",
        "description": "Power supplies and thermal systems for AI servers and data centers.",
    },
    {
        "name": "PCB Wet Process Equipment",
        "category": "equipment",
        "description": "Wet process tools such as etching, brown oxide, and drying equipment used in PCB and substrate manufacturing.",
    },
]

EXPOSURES = [
    ("TSMC", "Advanced Node", "manufacturer"),
    ("TSMC", "CoWoS / Advanced Packaging", "manufacturer"),
    ("ASE", "CoWoS / Advanced Packaging", "manufacturer"),
    ("欣興", "ABF Substrate", "supplier"),
    ("Gold Circuit", "PCB / CCL", "supplier"),
    ("Tripod", "PCB / CCL", "supplier"),
    ("Elite Material", "PCB / CCL", "supplier"),
    ("Wiwynn", "AI Server ODM", "manufacturer"),
    ("Quanta", "AI Server ODM", "manufacturer"),
    ("Delta", "Power / Cooling", "supplier"),
    # Temporary 2493/Yang Po article test coverage. Use schema-aligned relation_type.
    ("揚博", "PCB Wet Process Equipment", "exposed_to"),
    ("勝宏", "PCB / CCL", "exposed_to"),
    ("景旺", "PCB / CCL", "exposed_to"),
    ("深南電路", "PCB / CCL", "exposed_to"),
    ("深南電路", "ABF Substrate", "exposed_to"),
    ("臻鼎-KY", "PCB / CCL", "exposed_to"),
    ("臻鼎-KY", "ABF Substrate", "exposed_to"),
    ("華通", "PCB / CCL", "exposed_to"),
    ("Ibiden", "ABF Substrate", "exposed_to"),
    ("欣興", "ABF Substrate", "exposed_to"),
    ("南電", "ABF Substrate", "exposed_to"),
    ("景碩", "ABF Substrate", "exposed_to"),
]

RELATIONS = [
    ("CSP Capex", "AI Chip Demand", "drives"),
    ("AI Chip Demand", "Advanced Node", "drives"),
    ("AI Chip Demand", "HBM", "drives"),
    ("Advanced Node", "CoWoS / Advanced Packaging", "requires"),
    ("HBM", "CoWoS / Advanced Packaging", "requires"),
    ("CoWoS / Advanced Packaging", "ABF Substrate", "pulls_through"),
    ("ABF Substrate", "PCB / CCL", "pulls_through"),
    ("PCB / CCL", "AI Server ODM", "supplies"),
    ("AI Server ODM", "Power / Cooling", "requires"),
    ("PCB Wet Process Equipment", "PCB / CCL", "upstream_of"),
    ("PCB Wet Process Equipment", "ABF Substrate", "upstream_of"),
]


def get_or_create_company(db, company_data: dict) -> Company:
    company = db.scalar(select(Company).where(Company.name == company_data["name"]))

    if company is not None:
        return company

    company = Company(**company_data)
    db.add(company)
    db.flush()
    return company


def get_or_create_node(db, node_data: dict) -> SupplyChainNode:
    node = db.scalar(
        select(SupplyChainNode).where(SupplyChainNode.name == node_data["name"])
    )

    if node is not None:
        return node

    node = SupplyChainNode(**node_data)
    db.add(node)
    db.flush()
    return node


def create_exposure(
    db,
    company: Company,
    node: SupplyChainNode,
    exposure_type: str,
) -> None:
    existing = db.scalar(
        select(CompanyNodeExposure).where(
            CompanyNodeExposure.company_id == company.id,
            CompanyNodeExposure.node_id == node.id,
            CompanyNodeExposure.exposure_type == exposure_type,
        )
    )

    if existing is not None:
        return

    exposure = CompanyNodeExposure(
        company_id=company.id,
        node_id=node.id,
        exposure_type=exposure_type,
        description=f"{company.name} is exposed to {node.name}.",
        confidence_level="medium",
        evidence_text="Initial curated MVP graph seed.",
    )
    db.add(exposure)


def create_relation(
    db,
    from_node: SupplyChainNode,
    to_node: SupplyChainNode,
    relation_type: str,
) -> None:
    existing = db.scalar(
        select(SupplyChainNodeRelation).where(
            SupplyChainNodeRelation.from_node_id == from_node.id,
            SupplyChainNodeRelation.to_node_id == to_node.id,
            SupplyChainNodeRelation.relation_type == relation_type,
        )
    )

    if existing is not None:
        return

    relation = SupplyChainNodeRelation(
        from_node_id=from_node.id,
        to_node_id=to_node.id,
        relation_type=relation_type,
        description=f"{from_node.name} {relation_type} {to_node.name}.",
        confidence_level="medium",
        evidence_text="Initial curated MVP graph seed.",
    )
    db.add(relation)


def main() -> None:
    db = SessionLocal()
    try:
        companies = {}
        nodes = {}
        for company_data in COMPANIES:
            company = get_or_create_company(db, company_data)
            companies[company.name] = company

        for node_data in NODES:
            node = get_or_create_node(db, node_data)
            nodes[node.name] = node

        for company_name, node_name, exposure_type in EXPOSURES:
            create_exposure(
                db=db,
                company=companies[company_name],
                node=nodes[node_name],
                exposure_type=exposure_type,
            )

        for from_node_name, to_node_name, relation_type in RELATIONS:
            create_relation(
                db=db,
                from_node=nodes[from_node_name],
                to_node=nodes[to_node_name],
                relation_type=relation_type,
            )

        db.commit()

        print(f"Seeded {len(COMPANIES)} companies.")
        print(f"Seeded {len(NODES)} supply-chain nodes.")
        print(f"Seeded {len(EXPOSURES)} company-node exposures.")
        print(f"Seeded {len(RELATIONS)} supply-chain node relations.")

    finally:
        db.close()


if __name__ == "__main__":
    main()
