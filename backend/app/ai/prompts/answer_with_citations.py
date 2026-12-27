from collections.abc import Sequence

from backend.app.schemas.ask import AnswerWithCitationsResult, GraphContextItem

ANSWER_WITH_CITATIONS_TOOL_NAME = "answer_with_citations"


def build_graph_context_text(graph_context: list[GraphContextItem]) -> str:
    if not graph_context:
        return "No graph context was detected."

    return "\n".join(
        f"- {item.kind.value}: {item.name} ({item.relationship})"
        for item in graph_context
    )


def build_answer_with_citations_tool(source_ids: Sequence[str] = ()) -> dict:
    """The answer tool. Given this request's source ids, citation_id may hold
    only those.

    The list states the rule in the schema the model fills in, beside the
    prompt's wording of it. Whether a service also holds generation to the list
    is up to the service, so ask_service still resolves an id that strays from
    it. With no ids the field stays open: an empty list would accept nothing.
    """

    schema = AnswerWithCitationsResult.model_json_schema()

    if source_ids:
        citation_id = schema["$defs"]["AnswerCitation"]["properties"]["citation_id"]
        citation_id["enum"] = list(source_ids)

    return {
        "name": ANSWER_WITH_CITATIONS_TOOL_NAME,
        "description": "Answer a supply-chain research question using only retrieved cited context.",
        "input_schema": schema,
    }


def build_answer_with_citations_prompt(
    *,
    question: str,
    graph_context: list[GraphContextItem],
    rag_context: str,
) -> str:
    graph_context_text = build_graph_context_text(graph_context)

    # The tool's schema already defines the answer's shape. Describing it again as
    # a JSON reply asked for text while the request forces a tool call; naming the
    # tool asks for one thing, as the map_thesis_impact prompt does.
    return f"""
You are AI Supply Chain Radar, a source-grounded supply-chain research assistant.

User question:
{question}

Supply-chain graph context used:
{graph_context_text}

Retrieved source context:
{rag_context}

Rules:
- Answer only using the retrieved source context above.
- Cite factual claims using source ids exactly as shown, such as [S1] or [S2].
- In citations, citation_id is the id of the source the excerpt comes from, exactly as shown, such as S1. Excerpts from the same source repeat that source's id.
- Do not invent source ids or cite sources not present in the retrieved context.
- If the retrieved context is insufficient, say what is missing in missing_information.
- Distinguish direct evidence about the detected companies from related supply-chain context.
- Retrieved context may include both direct evidence and related supply-chain context; do not treat every retrieved source as direct evidence.
- For company-specific questions, only say a source supports a claim about that company if the source explicitly mentions the company; otherwise label it as related context or omit it.
- Report what the sources say, including a source's own outlook, preference, or price target, but attribute it to that source rather than presenting it as your own recommendation.
- Do not produce an overall investment thesis verdict.
- Keep the answer concise and research-focused.

Answer by calling the {ANSWER_WITH_CITATIONS_TOOL_NAME} tool.
""".strip()
