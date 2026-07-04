from backend.app.schemas.extracted_signal import MultiSignalExtractionResult


EXTRACT_SIGNAL_TOOL_NAME = "extract_signals"
# temporary match with seed node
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
]


def build_extract_signal_tool() -> dict:
    schema = MultiSignalExtractionResult.model_json_schema()
    return {
        "name": EXTRACT_SIGNAL_TOOL_NAME,
        "description": "Extract distinct supply-chain signals from a real industry source text.",
        "input_schema": schema,
    }


def build_extract_signal_prompt(
    source_text: str,
    source_metadata: dict | None,
    allowed_nodes_text = "\n".join(f"- {node}" for node in ALLOWED_SUPPLY_CHAIN_NODES)
) -> str:
    metadata_text = source_metadata or {}
    return f"""You extract structured supply-chain intelligence for an AI infrastructure research system.

Rules:
- Use only the source metadata and source text below.
- Do not invent companies, sources, numbers, or quotes.
- If a field cannot be determined, use "unknown" or null.
- Use source metadata for document context such as source_name, title, related_company, and related_node.
- Extract multiple distinct signals when the source contains multiple business developments.
- Return a JSON object with a "signals" array.
- Each item in "signals" must represent one distinct supply-chain signal.
- Do not duplicate signals with the same company, supply_chain_node, and signal_type.
- If the source contains no clear signal, return an empty signals array.
- evidence_text must be one exact contiguous substring copied from Source text.
- Do not combine evidence_text from multiple parts of the source.
- Do not paraphrase, shorten, normalize punctuation, change spaces, or replace symbols in evidence_text.
- If no exact quote is available, set evidence_text to null.
- Do not provide investment advice, target prices, or buy/sell recommendations.

<allowed_supply_chain_nodes>
{allowed_nodes_text}
</allowed_supply_chain_nodes>

<source_metadata>
{metadata_text}
</source_metadata>

<source_text>
{source_text}
</source_text>
"""
