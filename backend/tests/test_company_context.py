"""Which side of a link a neighbour is on: its supplier, its customer, or neither."""

import pytest

from backend.app.services.graph.company_context import neighbour_kind


@pytest.mark.parametrize(
    ("relation_type", "node_at_from", "node_at_to"),
    [
        ("supplier_to", "upstream_node", "downstream_node"),
        ("upstream_of", "upstream_node", "downstream_node"),
        ("customer_of", "downstream_node", "upstream_node"),
        ("downstream_of", "downstream_node", "upstream_node"),
        ("depends_on", "downstream_node", "upstream_node"),
        ("related_to", "related_node", "related_node"),
        ("a type the graph does not know", "related_node", "related_node"),
    ],
)
def test_the_type_says_who_supplies_whom(
    relation_type: str, node_at_from: str, node_at_to: str
) -> None:
    assert neighbour_kind(relation_type, "from") == node_at_from
    assert neighbour_kind(relation_type, "to") == node_at_to
