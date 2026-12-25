"""Turning a user's narrative into draft assumptions (week-10.md §2.2–§2.3)."""

from backend.app.ai.prompts.extract_signal import ALLOWED_SUPPLY_CHAIN_NODES
from backend.app.ai.prompts.rendering import render_prompt
from backend.app.schemas.thesis import ImpactWeight, ThesisDecompositionResult

THESIS_DECOMPOSITION_TOOL_NAME = "decompose_thesis"

# The three values the design names. ImpactWeight also has "unknown", which says
# nothing about how much a narrative leans on its own assumption.
OFFERED_IMPORTANCE = [ImpactWeight.HIGH, ImpactWeight.MEDIUM, ImpactWeight.LOW]


def build_thesis_decomposition_tool() -> dict:
    """The decomposition tool, offering only the listed nodes and three weights.

    The lists bind what the model is shown, not what the code accepts: the schema
    model keeps related_node_name as str | None and importance as ImpactWeight,
    so a stray value still validates, and the service matches a node name
    exactly or leaves it null. A rule only in the prompt let an off-list node
    through in R7; stated in the schema, Ask's citation ids went from 121/171 to
    199/199 exact in R8.

    The 17 node names are extraction's, so assumptions and signals share a
    vocabulary.
    """

    schema = ThesisDecompositionResult.model_json_schema()
    properties = schema["$defs"]["DecomposedAssumption"]["properties"]

    for option in properties["related_node_name"]["anyOf"]:
        if option.get("type") == "string":
            option["enum"] = list(ALLOWED_SUPPLY_CHAIN_NODES)

    # importance pointed at the shared ImpactWeight definition, which lists
    # "unknown"; it gets its own list here and the unused definition goes.
    importance = properties["importance"]
    importance.pop("$ref")
    importance.update(
        {"type": "string", "enum": [weight.value for weight in OFFERED_IMPORTANCE]}
    )
    del schema["$defs"]["ImpactWeight"]

    return {
        "name": THESIS_DECOMPOSITION_TOOL_NAME,
        "description": (
            "Split the user's narrative into testable assumptions, "
            "without judging the thesis."
        ),
        "input_schema": schema,
    }


# Rules and examples first, the narrative last. The examples cover three parts of
# the supply chain on purpose: examples from one industry get their sentence
# pattern copied onto narratives about another (week-10.md §2.3).
_INSTRUCTIONS = """You are the thesis decomposer of an AI infrastructure supply-chain research system.

Your task:
Split the user's narrative into testable assumptions. Each assumption will later be checked, one at a time, against signals extracted from industry sources. You do not judge whether the thesis is right.

What makes an assumption testable:
You can say what a passage in an industry source would look like if it supported the assumption, and what one would look like if it weakened it. A judgement of quality, an outlook or a mood has no such passage. No source can support or weaken it, so it would stay unresolved, and the user could not tell whether the sources or the assumption were at fault.

Examples, each a weak assumption rewritten as a testable one:

1. Weak: "Ampoc is a fundamentally sound company."
   No report can support or weaken "fundamentally sound".
   Testable: "Ampoc's orders for PCB wet-process equipment grow in 2026."
   A supporting passage would say: Ampoc reports a record order backlog from PCB makers.
   A weakening passage would say: PCB makers delay equipment purchases and Ampoc's orders fall.

2. Weak: "The outlook for HBM is bright."
   Whose outlook, over what period, and how bright counts as bright?
   Testable: "HBM supply stays short of AI accelerator demand through 2026."
   A supporting passage would say: memory makers report their 2026 HBM output fully booked.
   A weakening passage would say: HBM prices fall as new capacity comes online.

3. Weak: "Liquid cooling is the future of data centers."
   Testable: "Most new AI server racks shipped in 2026 use liquid cooling."
   A supporting passage would say: server makers report most AI rack orders specify liquid cooling.
   A weakening passage would say: customers keep ordering air-cooled racks for new AI deployments.

The examples show the kind of rewrite, not sentences to reuse. Follow the user's narrative, whatever part of the supply chain it covers.

Self-check for every assumption:
Before you include an assumption, ask what passage would support it and what passage would weaken it. If you cannot picture both, rewrite the assumption until you can, or leave it out.

Rules:
- Use only the user's narrative. Do not add companies, relationships, numbers or facts that the narrative does not state.
- Write each assumption as one sentence in English. Keep company and product names as the user wrote them, such as NVIDIA, Micron, CoWoS, ABF or HDI.
- Aim for 3 to 6 assumptions when the narrative holds that many. Do not pad: if it holds only one or two, return one or two.
- related_node_name is the supply-chain node the assumption is about: an exact name from <allowed_supply_chain_nodes>, or null if none fits. Do not create new node names.
- importance is how much the narrative depends on the assumption: high if the thesis falls without it, medium if it is weakened without it, low if it is a side point. It does not rate the opportunity.
- Keep the title close to the user's own words; do not rewrite it in the tone of an analyst report.
- Do not give an overall verdict on the thesis, a probability, a target price, or buy or sell advice.
"""

_NARRATIVE = """
<narrative>
{{ narrative }}
</narrative>

Answer by calling the decompose_thesis tool."""

# Recorded under this label. A changed text needs a new one (test_prompt_labels).
DECOMPOSE_THESIS_PROMPT_VERSION = "v1"

# The node list is written into the template text, built from the same constant
# the tool schema lists, so the two cannot disagree. Because it is part of the
# recorded text, changing the list changes the template, which needs a new label.
DECOMPOSE_THESIS_PROMPT_TEMPLATE = (
    _INSTRUCTIONS
    + "\n<allowed_supply_chain_nodes>\n"
    + "\n".join(f"- {name}" for name in ALLOWED_SUPPLY_CHAIN_NODES)
    + "\n</allowed_supply_chain_nodes>\n"
    + _NARRATIVE
)


def build_thesis_decomposition_prompt(
    *,
    narrative: str,
    template: str | None = None,
) -> str:
    """Render the decomposition prompt.

    ``template`` defaults to the version authored here; passing a stored
    ``PromptVersion.prompt_text`` reruns that version instead.
    """

    return render_prompt(
        template or DECOMPOSE_THESIS_PROMPT_TEMPLATE,
        {"narrative": narrative},
    )
