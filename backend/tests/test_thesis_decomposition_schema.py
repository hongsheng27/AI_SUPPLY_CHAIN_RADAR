"""The decomposition's output contract (week-10.md §2.2), checked without a model."""

import pytest
from pydantic import ValidationError

from backend.app.ai.prompts.decompose_thesis import (
    THESIS_DECOMPOSITION_TOOL_NAME,
    build_thesis_decomposition_tool,
)
from backend.app.ai.prompts.extract_signal import ALLOWED_SUPPLY_CHAIN_NODES
from backend.app.ai.providers.mock_provider import MockProvider
from backend.app.schemas.thesis import ThesisDecompositionResult


def assumption(**overrides) -> dict:
    return {
        "description": "CoWoS capacity stays short of AI accelerator demand.",
        "related_node_name": "CoWoS / Advanced Packaging",
        "importance": "high",
        **overrides,
    }


def decomposition(*assumptions: dict, **overrides) -> dict:
    return {
        "title": "Packaging stays tight",
        "assumptions": list(assumptions) or [assumption()],
        **overrides,
    }


def validate(data: dict) -> ThesisDecompositionResult:
    return ThesisDecompositionResult.model_validate(data)


@pytest.mark.parametrize("count", [1, 6])
def test_one_to_six_assumptions_are_accepted(count):
    result = validate(decomposition(*[assumption()] * count))

    assert len(result.assumptions) == count


@pytest.mark.parametrize("count", [0, 7])
def test_no_assumption_or_more_than_six_is_refused(count):
    # Six keeps the confirm step readable. One, not three, is the floor so a thin
    # narrative is not padded with invented assumptions.
    data = {"title": "Packaging stays tight", "assumptions": [assumption()] * count}

    with pytest.raises(ValidationError):
        validate(data)


def test_a_verdict_has_nowhere_to_go():
    with pytest.raises(ValidationError):
        validate(decomposition(verdict="the thesis holds"))

    with pytest.raises(ValidationError):
        validate(decomposition(assumption(probability=0.8)))


def test_an_assumption_may_name_no_node():
    result = validate(decomposition(assumption(related_node_name=None)))

    assert result.assumptions[0].related_node_name is None


def test_the_node_must_still_be_stated():
    # Nullable but required, so the model has to say "no node" outright.
    data = assumption()
    del data["related_node_name"]

    with pytest.raises(ValidationError):
        validate(decomposition(data))


def test_an_off_list_node_name_still_validates():
    # The list binds what the model is shown, not what the code accepts: one
    # stray name must not fail the whole decomposition. The service will match
    # names exactly and leave a stray one null.
    result = validate(decomposition(assumption(related_node_name="Memory")))

    assert result.assumptions[0].related_node_name == "Memory"


def test_importance_takes_only_impact_weight_values():
    with pytest.raises(ValidationError):
        validate(decomposition(assumption(importance="critical")))


def node_options(tool: dict) -> list[dict]:
    field = tool["input_schema"]["$defs"]["DecomposedAssumption"]["properties"][
        "related_node_name"
    ]
    return field["anyOf"]


def test_the_tool_offers_only_the_listed_nodes_or_null():
    options = node_options(build_thesis_decomposition_tool())

    assert {"type": "string", "enum": ALLOWED_SUPPLY_CHAIN_NODES} in options
    assert {"type": "null"} in options


def test_the_tool_asks_for_one_to_six_assumptions_and_nothing_else():
    schema = build_thesis_decomposition_tool()["input_schema"]
    assumptions = schema["properties"]["assumptions"]

    assert (assumptions["minItems"], assumptions["maxItems"]) == (1, 6)
    assert schema["additionalProperties"] is False
    assert schema["$defs"]["DecomposedAssumption"]["additionalProperties"] is False


def test_the_mock_decomposition_is_valid_and_names_only_listed_nodes():
    raw = MockProvider().generate_tool_input(
        prompt="Any narrative.",
        tool=build_thesis_decomposition_tool(),
        tool_name=THESIS_DECOMPOSITION_TOOL_NAME,
    )
    result = validate(raw)
    names = [item.related_node_name for item in result.assumptions]

    assert all(name in ALLOWED_SUPPLY_CHAIN_NODES for name in names if name)
    assert None in names
