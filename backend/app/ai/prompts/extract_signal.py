from backend.app.schemas.extracted_signal import ExtractedSignalCreate


EXTRACT_SIGNAL_TOOL_NAME = "extract_signal"


def build_extract_signal_tool() -> dict:
    schema = ExtractedSignalCreate.model_json_schema()
    return {
        "name": EXTRACT_SIGNAL_TOOL_NAME,
        "description": "Extract one supply-chain signal from a real industry source text.",
        "input_schema": schema,
    }


def build_extract_signal_prompt(
    source_text: str,
    source_metadata: dict | None,
) -> str:
    metadata_text = source_metadata or {}
    return f"""You extract structured supply-chain intelligence for an AI infrastructure research system.

Rules:
- Use only the source metadata and source text below.
- Do not invent companies, sources, numbers, or quotes.
- If a field cannot be determined, use "unknown" or null.
- Use source metadata for document context such as source_name, title, related_company, and related_node.
- evidence_text must be one exact contiguous substring copied from Source text.
- Do not combine evidence_text from multiple parts of the source.
- Do not paraphrase, shorten, normalize punctuation, change spaces, or replace symbols in evidence_text.
- If no exact quote is available, set evidence_text to null.
- Extract exactly one most important signal.
- Do not provide investment advice, target prices, or buy/sell recommendations.

Source metadata:
{metadata_text}

Source text:
{source_text}
"""
