from backend.app.ai.prompts.rendering import find_placeholders, render_prompt
from backend.app.schemas.extracted_signal import MultiSignalExtractionResult

EXTRACT_SIGNAL_TOOL_NAME = "extract_signals"
# Kept for callers that need the vocabulary as data. The prompt no longer
# reads it: see the comment on EXTRACT_SIGNAL_PROMPT_TEMPLATE.
ALLOWED_SUPPLY_CHAIN_NODES = [
    "CSP Capex",
    "AI Chip Demand",
    "Advanced Node",
    "CoWoS / Advanced Packaging",
    "HBM",
    "ABF Substrate",
    "PCB / CCL",
    "AI Server ODM",
    "Power / Cooling",
    "PCB Wet Process Equipment",
    "Memory (DRAM / NAND / NOR)",
    "Passive Components / MLCC",
    "Semiconductor Packaging & Testing (OSAT)",
    "Semiconductor & Advanced Packaging Equipment",
    "Data Center Optical Interconnect",
    "Power Semiconductors / Power IC",
    "Mature / Specialty Foundry",
]


# Asked for even though the parser tolerates their absence. A field with a default
# drops out of the generated schema's "required" list, which would tell the model it
# may omit them -- and an omitted annotation is a lost judgement, not a free pass.
# Requiring them in the request while accepting a reply without them asks for
# everything and survives a partial answer.
REQUESTED_SIGNAL_FIELDS = (
    "signal_type",
    "sentiment",
    "summary",
    "confidence_level",
    "evidence_level",
    "evidence_directness",
    "salience",
    "time_horizon",
)


def build_extract_signal_tool() -> dict:
    schema = MultiSignalExtractionResult.model_json_schema()
    signal_schema = schema.get("$defs", {}).get("ExtractedSignalCreate")

    if signal_schema is not None:
        required = set(signal_schema.get("required", []))
        signal_schema["required"] = sorted(required | set(REQUESTED_SIGNAL_FIELDS))

    return {
        "name": EXTRACT_SIGNAL_TOOL_NAME,
        "description": "Extract distinct supply-chain signals from a real industry source text.",
        "input_schema": schema,
    }


# Recorded under this label. A changed text needs a new one (test_prompt_labels).
EXTRACT_SIGNAL_PROMPT_VERSION = "v1.9-en"

# The allowed node list is written into the template literally rather than
# substituted at render time. A controlled vocabulary change alters what the
# model may output -- during the Week 9.5 spike, adding the eighteenth node
# regressed a case because the model chose the newer, more specific option. As a
# placeholder filled from the database it would change the prompt with no new
# PromptVersion; baked in, it forces one.
#
# English since R6, translated rule for rule from the Chinese template, which
# ai_radar records as v1.8.
EXTRACT_SIGNAL_PROMPT_TEMPLATE = """You are the structured extractor of an AI infrastructure supply-chain research system.

Rules:
- Use only the source metadata and source text below. Do not invent companies, sources, numbers or quotations.
- If a field cannot be determined, use "unknown" or null.
- Use the source metadata to understand the document's context, such as source_name, title, source_type, published_at, retrieved_at, language and region.
- If the source document contains several business developments, extract several distinct signals.
- Return one JSON object whose top level must contain a "signals" array.
- Each item in "signals" must represent one distinct supply-chain signal.
- Do not extract a signal twice for the same company, supply_chain_node and signal_type.
- If the source document contains no clear supply-chain signal, return an empty signals array.
- In the company field, keep the most explicit company name, English name or ticker that appears in the source text; do not translate company names yourself.
- section_subject is the company that the section containing this text is about, determined from the document's structure; it may be unknown.
- If the source text names no company itself but describes the operations of section_subject, set company to section_subject.
- If the source text explicitly names another company, follow the source text, not section_subject.
- section_subject only supplies a subject the text leaves out; never use it to override a company the text names.
- company must be the party whose own situation the text directly describes as changing. Another party upstream or downstream that causes the change, and companies mentioned as examples, specification references or platform examples, are not this signal's company.
- If what is changing is a segment of the supply chain rather than a company, set company to null and express that segment with supply_chain_node. A company name appearing in the text is not enough to make it the company.
- Write summary in English, keeping proper nouns such as NVIDIA, Micron, CoWoS, ABF, GPU and ASIC as they are written.
- Enum fields must use the English values the schema allows, for example signal_type, sentiment and evidence_level.
- evidence_level judges where the claim comes from, not how explicitly the sentence is written.
- primary is only for documents that are original records produced by the party itself, such as the company's own annual report, financial statements, earnings call transcript, regulatory filings or official presentation.
- A document in which a third party relays, summarizes or compiles what the party said is secondary. A summary is not an original record: a document whose title says "Earnings Call Summary" is a version compiled by someone else, so it is secondary rather than primary, even when the paragraph quotes management, financial figures or product specifications.
- When the paragraph is the writer's own inference, forecast, causal judgement or assessment, it is tertiary. The test is that the writer makes the claim rather than relays it; a research firm's judging language is a common sign, but not a requirement.
- Judge evidence_directness and evidence_level independently; neither may sway the other.
- evidence_directness looks only at the relationship between the evidence text and this signal's company or node: text directly describing an event at that company or node is direct; text describing its customers, suppliers, upstream or downstream parties or peers, affecting it indirectly, is indirect; a background connection only is contextual.
- The nature of the source document does not affect evidence_directness. A secondary industry study can contain direct evidence.
- For supply_chain_node, prefer an exact name from <allowed_supply_chain_nodes>; if no node fits, use null.
- Do not create new supply-chain node labels.
- evidence_text must be one contiguous substring copied verbatim from the source text.
- evidence_text must not join separate passages of the source text.
- evidence_text must not be rewritten, shortened, translated, have its punctuation normalized, have its whitespace changed or have its symbols replaced.
- evidence_text must keep the source text's original characters, including punctuation (such as curly quotes “ ” ‘ ’ and dashes – —), whitespace, ~, ..., …, %, letter case and number formatting.
- Do not turn curly quotes into straight quotes or dashes into hyphens; for example, do not change "’" to "'".
- If there is no evidence_text that can be copied verbatim, set it to null.
- Do not give investment advice, target prices, buy or sell recommendations, or an overall thesis verdict.

<allowed_supply_chain_nodes>
- CSP Capex
- AI Chip Demand
- Advanced Node
- CoWoS / Advanced Packaging
- HBM
- ABF Substrate
- PCB / CCL
- AI Server ODM
- Power / Cooling
- PCB Wet Process Equipment
- Memory (DRAM / NAND / NOR)
- Passive Components / MLCC
- Semiconductor Packaging & Testing (OSAT)
- Semiconductor & Advanced Packaging Equipment
- Data Center Optical Interconnect
- Power Semiconductors / Power IC
- Mature / Specialty Foundry
</allowed_supply_chain_nodes>

<source_metadata>
title: {{ title }}
section_subject: {{ section_subject }}
source_name: {{ source_name }}
source_type: {{ source_type }}
url: {{ url }}
published_at: {{ published_at }}
retrieved_at: {{ retrieved_at }}
language: {{ language }}
region: {{ region }}
</source_metadata>

<source_text>
{{ source_text }}
</source_text>
"""

METADATA_FIELDS = (
    "title",
    # Which company the segment belongs to, taken from document structure rather
    # than from this text. A segment describing a company's business is often a
    # separate unit from the heading that names it: feeding one such body alone
    # attributed 0 of 6 signals correctly, and the next company's body 1 of 7,
    # twice to the wrong company. With the heading present both went to 100%.
    "section_subject",
    "source_name",
    "source_type",
    "url",
    "published_at",
    "retrieved_at",
    "language",
    "region",
)


# Everything before this marker is identical on every call: the rules and the
# controlled vocabulary. Everything after it is the segment's metadata and text.
CACHE_BOUNDARY = "\n<source_metadata>"


def cacheable_prefix(template: str | None = None) -> str:
    """The leading part of the rendered prompt that never varies.

    Reading one segment per call rather than one document made this the dominant
    cost: the fixed rules and tool schema are resent for every segment.

    Split rather than restructured, because the two text blocks concatenate to
    exactly the string that was rendered before -- the model sees what it saw, so
    earlier measurements stay comparable. Moving the rules into a system prompt
    would cache as well and would also change what the model is shown.
    """

    resolved = template or EXTRACT_SIGNAL_PROMPT_TEMPLATE
    index = resolved.find(CACHE_BOUNDARY)

    if index == -1:
        # A recorded version may predate the marker. Caching is an optimisation, so
        # its absence is not an error.
        return ""

    if resolved.count(CACHE_BOUNDARY) != 1:
        raise ValueError(
            f"{CACHE_BOUNDARY!r} occurs {resolved.count(CACHE_BOUNDARY)} times in the "
            "template, so the cache boundary is ambiguous. A marker that also appears "
            "inside a rule silently truncated this prompt once before."
        )

    return resolved[:index]


def build_extract_signal_prompt_template() -> str:
    """The template as authored in code, for registering a new PromptVersion."""

    return EXTRACT_SIGNAL_PROMPT_TEMPLATE


def build_extract_signal_prompt(
    source_text: str,
    source_metadata: dict | None,
    template: str | None = None,
) -> str:
    """Render a prompt.

    ``template`` defaults to the version authored in code, which is what the
    product uses. The evaluation harness passes a stored
    ``PromptVersion.prompt_text`` instead, so any recorded version can be rerun
    without checking out old code.
    """

    metadata = source_metadata or {}
    available = {"source_text": source_text}

    for field in METADATA_FIELDS:
        value = metadata.get(field)
        # Absent metadata is stated as "unknown" rather than left blank: the
        # rules tell the model to use "unknown" when a field cannot be
        # determined, and a blank value reads as a missing instruction.
        available[field] = "unknown" if value in (None, "") else str(value)

    resolved_template = template or EXTRACT_SIGNAL_PROMPT_TEMPLATE

    # Narrowed to what this template declares. An older recorded version may
    # carry fewer metadata fields than the current code offers, and that is not
    # an error. render_prompt still refuses a template asking for something this
    # function cannot supply.
    declared = find_placeholders(resolved_template)
    values = {name: available[name] for name in declared if name in available}

    return render_prompt(resolved_template, values)
