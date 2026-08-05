"""normalize graph edges

Revision ID: d2f8a6c4b930
Revises: 9c4e2b7a1f60
Create Date: 2026-08-04 00:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d2f8a6c4b930"
down_revision: str | Sequence[str] | None = "9c4e2b7a1f60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LEGACY_EVIDENCE = "Initial curated MVP graph seed."

EXPOSURE_TYPES = [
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
]

KEPT_RELATIONS = [
    (
        "AI Chip Demand",
        "Advanced Node",
        "drives",
        "depends_on",
        "https://investanchors.com/user/vip_contents/17845464411601",
        "受限先進製程晶圓代工產能瓶頸，導致CPU廠商優先滿足Server CPU訂單",
    ),
    (
        "AI Chip Demand",
        "HBM",
        "drives",
        "related_to",
        "https://investanchors.com/user/vip_contents/17851423381603",
        "受惠於AI資料中心對於Server DRAM、HBM需求強勁",
    ),
    (
        "CoWoS / Advanced Packaging",
        "ABF Substrate",
        "pulls_through",
        "depends_on",
        "https://investanchors.com/user/vip_contents/17845464411601",
        "隨著下一代AI晶片封裝尺寸持續增加，將消耗更多ABF載板產能",
    ),
    (
        "PCB Wet Process Equipment",
        "PCB / CCL",
        "upstream_of",
        "upstream_of",
        "https://investanchors.com/user/vip_contents/17845464411601",
        "揚博為濕製程設備領導廠商，無論是哪家PCB廠商擴產都有機會爭取訂單",
    ),
]

REMOVED_RELATIONS = [
    ("CSP Capex", "AI Chip Demand", "drives"),
    ("Advanced Node", "CoWoS / Advanced Packaging", "requires"),
    ("HBM", "CoWoS / Advanced Packaging", "requires"),
    ("ABF Substrate", "PCB / CCL", "pulls_through"),
    ("PCB / CCL", "AI Server ODM", "supplies"),
    ("AI Server ODM", "Power / Cooling", "requires"),
    ("PCB Wet Process Equipment", "ABF Substrate", "upstream_of"),
]


def _tables() -> tuple[sa.Table, sa.Table, sa.Table, sa.Table, sa.Table]:
    metadata = sa.MetaData()
    companies = sa.Table(
        "companies",
        metadata,
        sa.Column("id", sa.Integer()),
        sa.Column("name", sa.String()),
    )
    nodes = sa.Table(
        "supply_chain_nodes",
        metadata,
        sa.Column("id", sa.Integer()),
        sa.Column("name", sa.String()),
    )
    exposures = sa.Table(
        "company_node_exposures",
        metadata,
        sa.Column("id", sa.Integer()),
        sa.Column("company_id", sa.Integer()),
        sa.Column("node_id", sa.Integer()),
        sa.Column("exposure_type", sa.String()),
        sa.Column("description", sa.String()),
        sa.Column("confidence_level", sa.String()),
        sa.Column("source_document_id", sa.Integer()),
        sa.Column("evidence_text", sa.String()),
    )
    relations = sa.Table(
        "supply_chain_node_relations",
        metadata,
        sa.Column("id", sa.Integer()),
        sa.Column("from_node_id", sa.Integer()),
        sa.Column("to_node_id", sa.Integer()),
        sa.Column("relation_type", sa.String()),
        sa.Column("description", sa.String()),
        sa.Column("confidence_level", sa.String()),
        sa.Column("source_document_id", sa.Integer()),
        sa.Column("evidence_text", sa.String()),
    )
    sources = sa.Table(
        "source_documents",
        metadata,
        sa.Column("id", sa.Integer()),
        sa.Column("url", sa.String()),
        sa.Column("raw_text", sa.String()),
    )
    return companies, nodes, exposures, relations, sources


def _named_id(bind, table: sa.Table, name: str) -> int | None:
    return bind.scalar(sa.select(table.c.id).where(table.c.name == name))


def _source_id(bind, sources: sa.Table, url: str, evidence: str) -> int | None:
    return bind.scalar(
        sa.select(sources.c.id).where(
            sources.c.url == url,
            sources.c.raw_text.contains(evidence),
        )
    )


def upgrade() -> None:
    bind = op.get_bind()
    companies, nodes, exposures, relations, sources = _tables()

    for company_name, node_name, old_type in EXPOSURE_TYPES:
        company_id = _named_id(bind, companies, company_name)
        node_id = _named_id(bind, nodes, node_name)
        if company_id is None or node_id is None:
            continue
        bind.execute(
            exposures.update()
            .where(
                exposures.c.company_id == company_id,
                exposures.c.node_id == node_id,
                exposures.c.exposure_type == old_type,
            )
            .values(exposure_type="exposed_to", evidence_text=None)
        )

    company_id = _named_id(bind, companies, "欣興")
    node_id = _named_id(bind, nodes, "ABF Substrate")
    if company_id is not None and node_id is not None:
        duplicate_rows = bind.execute(
            sa.select(
                exposures.c.id,
                exposures.c.source_document_id,
            )
            .where(
                exposures.c.company_id == company_id,
                exposures.c.node_id == node_id,
                exposures.c.exposure_type == "exposed_to",
            )
            .order_by(
                exposures.c.source_document_id.desc().nulls_last(),
                exposures.c.id,
            )
        ).all()
        for duplicate_id, _ in duplicate_rows[1:]:
            bind.execute(
                exposures.delete().where(exposures.c.id == duplicate_id)
            )

    bind.execute(
        exposures.update()
        .where(
            exposures.c.source_document_id.is_(None),
            exposures.c.evidence_text == LEGACY_EVIDENCE,
        )
        .values(evidence_text=None)
    )

    for (
        from_name,
        to_name,
        old_type,
        new_type,
        source_url,
        evidence,
    ) in KEPT_RELATIONS:
        from_id = _named_id(bind, nodes, from_name)
        to_id = _named_id(bind, nodes, to_name)
        if from_id is None or to_id is None:
            continue
        source_id = _source_id(bind, sources, source_url, evidence)
        bind.execute(
            relations.update()
            .where(
                relations.c.from_node_id == from_id,
                relations.c.to_node_id == to_id,
                relations.c.relation_type == old_type,
            )
            .values(
                relation_type=new_type,
                description=f"{from_name} {new_type} {to_name}.",
                source_document_id=source_id,
                evidence_text=evidence if source_id is not None else None,
            )
        )

    for from_name, to_name, relation_type in REMOVED_RELATIONS:
        from_id = _named_id(bind, nodes, from_name)
        to_id = _named_id(bind, nodes, to_name)
        if from_id is None or to_id is None:
            continue
        bind.execute(
            relations.delete().where(
                relations.c.from_node_id == from_id,
                relations.c.to_node_id == to_id,
                relations.c.relation_type == relation_type,
                relations.c.source_document_id.is_(None),
                relations.c.evidence_text == LEGACY_EVIDENCE,
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    companies, nodes, exposures, relations, _ = _tables()

    for company_name, node_name, old_type in EXPOSURE_TYPES:
        company_id = _named_id(bind, companies, company_name)
        node_id = _named_id(bind, nodes, node_name)
        if company_id is None or node_id is None:
            continue
        bind.execute(
            exposures.update()
            .where(
                exposures.c.company_id == company_id,
                exposures.c.node_id == node_id,
                exposures.c.exposure_type == "exposed_to",
            )
            .values(exposure_type=old_type, evidence_text=LEGACY_EVIDENCE)
        )

    company_id = _named_id(bind, companies, "欣興")
    node_id = _named_id(bind, nodes, "ABF Substrate")
    if company_id is not None and node_id is not None:
        bind.execute(
            exposures.insert().values(
                company_id=company_id,
                node_id=node_id,
                exposure_type="exposed_to",
                description="欣興 is exposed to ABF Substrate.",
                confidence_level="medium",
                source_document_id=None,
                evidence_text=LEGACY_EVIDENCE,
            )
        )

    for (
        from_name,
        to_name,
        old_type,
        new_type,
        _,
        _,
    ) in KEPT_RELATIONS:
        from_id = _named_id(bind, nodes, from_name)
        to_id = _named_id(bind, nodes, to_name)
        if from_id is None or to_id is None:
            continue
        bind.execute(
            relations.update()
            .where(
                relations.c.from_node_id == from_id,
                relations.c.to_node_id == to_id,
                relations.c.relation_type == new_type,
            )
            .values(
                relation_type=old_type,
                description=f"{from_name} {old_type} {to_name}.",
                source_document_id=None,
                evidence_text=LEGACY_EVIDENCE,
            )
        )

    for from_name, to_name, relation_type in REMOVED_RELATIONS:
        from_id = _named_id(bind, nodes, from_name)
        to_id = _named_id(bind, nodes, to_name)
        if from_id is None or to_id is None:
            continue
        bind.execute(
            relations.insert().values(
                from_node_id=from_id,
                to_node_id=to_id,
                relation_type=relation_type,
                description=f"{from_name} {relation_type} {to_name}.",
                confidence_level="medium",
                source_document_id=None,
                evidence_text=LEGACY_EVIDENCE,
            )
        )
