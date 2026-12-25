from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import CompanyNodeExposure, SupplyChainNodeRelation
from backend.app.schemas.workspace import (
    GraphEdgeType,
    GraphEntityType,
    GraphVisualizationEdge,
    GraphVisualizationNode,
    GraphVisualizationResponse,
    GraphVisualizationStats,
)
from backend.app.services.common.read_service_helpers import normalize_relation_type
from backend.app.services.graph.graph_read_service import list_companies, list_nodes

LEGACY_SOURCE_WARNING = "This legacy edge has no source_document_id."


def _schema_warning(
    relation_warning: str | None,
    source_document_id: int | None,
) -> str | None:
    warnings = [relation_warning]
    if source_document_id is None:
        warnings.append(LEGACY_SOURCE_WARNING)
    combined = " ".join(warning for warning in warnings if warning)
    return combined or None


def get_graph_visualization(db: Session) -> GraphVisualizationResponse:
    company_items = list_companies(db).items
    node_items = list_nodes(db).items
    connection_counts: Counter[str] = Counter()
    edges: list[GraphVisualizationEdge] = []
    legacy_edge_count = 0

    relation_rows = db.scalars(
        select(SupplyChainNodeRelation).order_by(SupplyChainNodeRelation.id)
    ).all()
    for relation in relation_rows:
        relation_type, relation_warning = normalize_relation_type(
            relation.relation_type,
        )
        source_id = f"node:{relation.from_node_id}"
        target_id = f"node:{relation.to_node_id}"
        connection_counts.update((source_id, target_id))
        legacy_edge_count += int(
            relation_warning is not None or relation.source_document_id is None
        )
        edges.append(
            GraphVisualizationEdge(
                id=f"relation:{relation.id}",
                edge_type=GraphEdgeType.NODE_RELATION,
                source=source_id,
                target=target_id,
                relation_type=relation_type,
                description=relation.description,
                confidence_level=relation.confidence_level,
                evidence_text=relation.evidence_text,
                source_document_id=relation.source_document_id,
                schema_warning=_schema_warning(
                    relation_warning,
                    relation.source_document_id,
                ),
            )
        )

    exposure_rows = db.scalars(
        select(CompanyNodeExposure).order_by(CompanyNodeExposure.id)
    ).all()
    for exposure in exposure_rows:
        relation_type, relation_warning = normalize_relation_type(
            exposure.exposure_type,
        )
        source_id = f"company:{exposure.company_id}"
        target_id = f"node:{exposure.node_id}"
        connection_counts.update((source_id, target_id))
        legacy_edge_count += int(
            relation_warning is not None or exposure.source_document_id is None
        )
        edges.append(
            GraphVisualizationEdge(
                id=f"exposure:{exposure.id}",
                edge_type=GraphEdgeType.COMPANY_EXPOSURE,
                source=source_id,
                target=target_id,
                relation_type=relation_type,
                description=exposure.description,
                confidence_level=exposure.confidence_level,
                evidence_text=exposure.evidence_text,
                source_document_id=exposure.source_document_id,
                schema_warning=_schema_warning(
                    relation_warning,
                    exposure.source_document_id,
                ),
            )
        )

    nodes = [
        GraphVisualizationNode(
            id=f"node:{node.id}",
            entity_type=GraphEntityType.SUPPLY_CHAIN_NODE,
            entity_id=node.id,
            label=node.name,
            subtitle=node.category,
            signal_count=node.signal_count,
            connection_count=connection_counts[f"node:{node.id}"],
        )
        for node in node_items
    ]
    nodes.extend(
        GraphVisualizationNode(
            id=f"company:{company.id}",
            entity_type=GraphEntityType.COMPANY,
            entity_id=company.id,
            label=company.name,
            subtitle=company.ticker or company.industry,
            signal_count=company.signal_count,
            connection_count=connection_counts[f"company:{company.id}"],
        )
        for company in company_items
    )

    return GraphVisualizationResponse(
        nodes=nodes,
        edges=edges,
        stats=GraphVisualizationStats(
            supply_chain_node_count=len(node_items),
            company_count=len(company_items),
            node_relation_count=len(relation_rows),
            company_exposure_count=len(exposure_rows),
            legacy_edge_count=legacy_edge_count,
        ),
        boundary_note=(
            "This view renders persisted SQL relationships only. It does not "
            "infer new edges, call an AI provider, or produce a thesis verdict."
        ),
    )
