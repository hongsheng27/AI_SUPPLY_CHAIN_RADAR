"""How far a signal is from a thesis on the supply-chain graph.

    direct    both are on the same node
    one_hop   their nodes are linked, in either direction
    unclear   either has no node, or no single link joins them

one_hop says the nodes are neighbours, not that one causes the other. Longer
paths are not searched, so multi_hop is never returned.
"""

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.supply_chain_node_relation import (
    SupplyChainNodeRelation,
)
from backend.app.models.thesis import InvestmentThesis
from backend.app.schemas.thesis import GraphDistance


def calculate_graph_distance(
    *,
    db: Session,
    thesis: InvestmentThesis,
    signal: ExtractedSignal,
) -> GraphDistance:
    thesis_node_id = thesis.related_node_id
    signal_node_id = signal.node_id

    if thesis_node_id is None or signal_node_id is None:
        return GraphDistance.UNCLEAR

    if thesis_node_id == signal_node_id:
        return GraphDistance.DIRECT

    relation_id = db.scalar(
        select(SupplyChainNodeRelation.id)
        .where(
            or_(
                and_(
                    SupplyChainNodeRelation.from_node_id == signal_node_id,
                    SupplyChainNodeRelation.to_node_id == thesis_node_id,
                ),
                and_(
                    SupplyChainNodeRelation.from_node_id == thesis_node_id,
                    SupplyChainNodeRelation.to_node_id == signal_node_id,
                ),
            )
        )
        .limit(1)
    )

    if relation_id is not None:
        return GraphDistance.ONE_HOP

    return GraphDistance.UNCLEAR
