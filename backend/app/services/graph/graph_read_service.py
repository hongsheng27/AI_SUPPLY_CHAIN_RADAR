from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from backend.app.models import (
    Company,
    CompanyNodeExposure,
    ExtractedSignal,
    SupplyChainNode,
    SupplyChainNodeRelation,
)
from backend.app.schemas.workspace import (
    CompanyDetailResponse,
    CompanyExposureRead,
    CompanyListItem,
    CompanyListResponse,
    GraphDirection,
    NodeCompanyRead,
    NodeDetailResponse,
    NodeListItem,
    NodeListResponse,
    NodeRelationRead,
)
from backend.app.services.common.read_service_helpers import (
    list_traceable_signals,
    normalize_relation_type,
)
from backend.app.services.signals.extraction_run_service import (
    current_extraction_run_ids,
)

LEGACY_SOURCE_WARNING = "This legacy edge has no source_document_id."


def _edge_schema_warning(
    relation_warning: str | None,
    source_document_id: int | None,
) -> str | None:
    warnings = [relation_warning]
    if source_document_id is None:
        warnings.append(LEGACY_SOURCE_WARNING)
    combined = " ".join(warning for warning in warnings if warning)
    return combined or None


def list_companies(db: Session) -> CompanyListResponse:
    exposure_counts = (
        select(
            CompanyNodeExposure.company_id,
            func.count(CompanyNodeExposure.id).label("count"),
        )
        .group_by(CompanyNodeExposure.company_id)
        .subquery()
    )
    signal_counts = (
        select(
            ExtractedSignal.company_id,
            func.count(ExtractedSignal.id).label("count"),
        )
        .where(
            ExtractedSignal.company_id.is_not(None),
            ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids()),
        )
        .group_by(ExtractedSignal.company_id)
        .subquery()
    )
    rows = db.execute(
        select(
            Company,
            func.coalesce(exposure_counts.c.count, 0),
            func.coalesce(signal_counts.c.count, 0),
        )
        .outerjoin(
            exposure_counts,
            exposure_counts.c.company_id == Company.id,
        )
        .outerjoin(
            signal_counts,
            signal_counts.c.company_id == Company.id,
        )
        .order_by(Company.name)
    ).all()

    items = [
        CompanyListItem(
            id=company.id,
            name=company.name,
            name_en=company.name_en,
            ticker=company.ticker,
            exchange=company.exchange,
            industry=company.industry,
            exposure_count=int(exposure_count),
            signal_count=int(signal_count),
        )
        for company, exposure_count, signal_count in rows
    ]
    return CompanyListResponse(items=items, total=len(items))


def get_company_detail(
    db: Session,
    company_id: int,
) -> CompanyDetailResponse | None:
    company = db.get(Company, company_id)
    if company is None:
        return None

    exposure_rows = db.execute(
        select(CompanyNodeExposure, SupplyChainNode)
        .join(
            SupplyChainNode,
            SupplyChainNode.id == CompanyNodeExposure.node_id,
        )
        .where(CompanyNodeExposure.company_id == company_id)
        .order_by(SupplyChainNode.name)
    ).all()

    exposures = []
    for exposure, node in exposure_rows:
        exposure_type, warning = normalize_relation_type(
            exposure.exposure_type,
        )
        exposures.append(
            CompanyExposureRead(
                id=exposure.id,
                node_id=node.id,
                node_name=node.name,
                exposure_type=exposure_type,
                description=exposure.description,
                confidence_level=exposure.confidence_level,
                evidence_text=exposure.evidence_text,
                source_document_id=exposure.source_document_id,
                schema_warning=_edge_schema_warning(
                    warning,
                    exposure.source_document_id,
                ),
            )
        )

    return CompanyDetailResponse(
        id=company.id,
        ticker=company.ticker,
        exchange=company.exchange,
        name=company.name,
        name_en=company.name_en,
        country=company.country,
        industry=company.industry,
        description=company.description,
        website=company.website,
        exposures=exposures,
        recent_signals=list_traceable_signals(
            db,
            company_id=company_id,
        ),
    )


def list_nodes(db: Session) -> NodeListResponse:
    company_counts = (
        select(
            CompanyNodeExposure.node_id,
            func.count(CompanyNodeExposure.id).label("count"),
        )
        .group_by(CompanyNodeExposure.node_id)
        .subquery()
    )
    incoming_counts = (
        select(
            SupplyChainNodeRelation.to_node_id.label("node_id"),
            func.count(SupplyChainNodeRelation.id).label("count"),
        )
        .group_by(SupplyChainNodeRelation.to_node_id)
        .subquery()
    )
    outgoing_counts = (
        select(
            SupplyChainNodeRelation.from_node_id.label("node_id"),
            func.count(SupplyChainNodeRelation.id).label("count"),
        )
        .group_by(SupplyChainNodeRelation.from_node_id)
        .subquery()
    )
    signal_counts = (
        select(
            ExtractedSignal.node_id,
            func.count(ExtractedSignal.id).label("count"),
        )
        .where(
            ExtractedSignal.node_id.is_not(None),
            ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids()),
        )
        .group_by(ExtractedSignal.node_id)
        .subquery()
    )
    rows = db.execute(
        select(
            SupplyChainNode,
            func.coalesce(company_counts.c.count, 0),
            func.coalesce(incoming_counts.c.count, 0),
            func.coalesce(outgoing_counts.c.count, 0),
            func.coalesce(signal_counts.c.count, 0),
        )
        .outerjoin(
            company_counts,
            company_counts.c.node_id == SupplyChainNode.id,
        )
        .outerjoin(
            incoming_counts,
            incoming_counts.c.node_id == SupplyChainNode.id,
        )
        .outerjoin(
            outgoing_counts,
            outgoing_counts.c.node_id == SupplyChainNode.id,
        )
        .outerjoin(
            signal_counts,
            signal_counts.c.node_id == SupplyChainNode.id,
        )
        .order_by(SupplyChainNode.name)
    ).all()

    items = [
        NodeListItem(
            id=node.id,
            name=node.name,
            category=node.category,
            company_count=int(company_count),
            incoming_relation_count=int(incoming_count),
            outgoing_relation_count=int(outgoing_count),
            signal_count=int(signal_count),
        )
        for (
            node,
            company_count,
            incoming_count,
            outgoing_count,
            signal_count,
        ) in rows
    ]
    return NodeListResponse(items=items, total=len(items))


def _relation_read(
    relation: SupplyChainNodeRelation,
    from_name: str,
    to_name: str,
    direction: GraphDirection,
) -> NodeRelationRead:
    relation_type, warning = normalize_relation_type(
        relation.relation_type,
    )
    return NodeRelationRead(
        id=relation.id,
        direction=direction,
        from_node_id=relation.from_node_id,
        from_node_name=from_name,
        to_node_id=relation.to_node_id,
        to_node_name=to_name,
        relation_type=relation_type,
        description=relation.description,
        confidence_level=relation.confidence_level,
        evidence_text=relation.evidence_text,
        source_document_id=relation.source_document_id,
        schema_warning=_edge_schema_warning(
            warning,
            relation.source_document_id,
        ),
    )


def get_node_detail(
    db: Session,
    node_id: int,
) -> NodeDetailResponse | None:
    node = db.get(SupplyChainNode, node_id)
    if node is None:
        return None

    from_node = aliased(SupplyChainNode)
    to_node = aliased(SupplyChainNode)
    relation_rows = db.execute(
        select(
            SupplyChainNodeRelation,
            from_node.name,
            to_node.name,
        )
        .join(
            from_node,
            from_node.id == SupplyChainNodeRelation.from_node_id,
        )
        .join(
            to_node,
            to_node.id == SupplyChainNodeRelation.to_node_id,
        )
        .where(
            (SupplyChainNodeRelation.from_node_id == node_id)
            | (SupplyChainNodeRelation.to_node_id == node_id)
        )
        .order_by(SupplyChainNodeRelation.id)
    ).all()

    incoming_relations = []
    outgoing_relations = []
    for relation, from_name, to_name in relation_rows:
        if relation.from_node_id == node_id:
            outgoing_relations.append(
                _relation_read(
                    relation,
                    from_name,
                    to_name,
                    GraphDirection.OUTGOING,
                )
            )
        else:
            incoming_relations.append(
                _relation_read(
                    relation,
                    from_name,
                    to_name,
                    GraphDirection.INCOMING,
                )
            )

    company_rows = db.execute(
        select(CompanyNodeExposure, Company)
        .join(
            Company,
            Company.id == CompanyNodeExposure.company_id,
        )
        .where(CompanyNodeExposure.node_id == node_id)
        .order_by(Company.name)
    ).all()
    related_companies = []
    for exposure, company in company_rows:
        exposure_type, warning = normalize_relation_type(
            exposure.exposure_type,
        )
        related_companies.append(
            NodeCompanyRead(
                company_id=company.id,
                company_name=company.name,
                ticker=company.ticker,
                exposure_type=exposure_type,
                description=exposure.description,
                confidence_level=exposure.confidence_level,
                evidence_text=exposure.evidence_text,
                source_document_id=exposure.source_document_id,
                schema_warning=_edge_schema_warning(
                    warning,
                    exposure.source_document_id,
                ),
            )
        )

    return NodeDetailResponse(
        id=node.id,
        name=node.name,
        category=node.category,
        description=node.description,
        incoming_relations=incoming_relations,
        outgoing_relations=outgoing_relations,
        related_companies=related_companies,
        recent_signals=list_traceable_signals(
            db,
            node_id=node_id,
        ),
    )
