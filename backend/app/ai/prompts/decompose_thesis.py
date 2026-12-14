"""Turning a user's narrative into draft assumptions (week-10.md §2.2–§2.3).

10.02 holds the tool only; the prompt comes in 10.03.
"""

from backend.app.ai.prompts.extract_signal import ALLOWED_SUPPLY_CHAIN_NODES
from backend.app.schemas.thesis import ThesisDecompositionResult

THESIS_DECOMPOSITION_TOOL_NAME = "decompose_thesis"


def build_thesis_decomposition_tool() -> dict:
    """The decomposition tool, offering only the listed node names.

    The list binds what the model is shown, not what the code accepts:
    related_node_name stays str | None in the schema model, so a stray name still
    validates and the service matches it exactly or leaves it null. A rule only
    in the prompt let an off-list node through in R7; stated in the schema, Ask's
    citation ids went from 121/171 to 199/199 exact in R8.

    The 17 names are extraction's, so assumptions and signals share a vocabulary.
    """

    schema = ThesisDecompositionResult.model_json_schema()
    node_field = schema["$defs"]["DecomposedAssumption"]["properties"][
        "related_node_name"
    ]

    for option in node_field["anyOf"]:
        if option.get("type") == "string":
            option["enum"] = list(ALLOWED_SUPPLY_CHAIN_NODES)

    return {
        "name": THESIS_DECOMPOSITION_TOOL_NAME,
        "description": (
            "Split the user's narrative into testable assumptions, "
            "without judging the thesis."
        ),
        "input_schema": schema,
    }
