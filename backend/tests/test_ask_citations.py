import logging

from backend.app.ai.prompts.answer_with_citations import (
    build_answer_with_citations_prompt,
    build_answer_with_citations_tool,
)
from backend.app.ai.providers.base import LLMProvider
from backend.app.rag.context_builder import build_cited_context_chunks
from backend.app.rag.retrieval import RetrievedChunk
from backend.app.schemas.ask import AnswerCitation, AnswerWithCitationsResult
from backend.app.services.ask.ask_service import (
    build_ask_response,
    generate_answer_with_citations,
    resolve_cited_chunk,
)


def chunk(chunk_id: int, document_id: int) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        source_document_id=document_id,
        source_title=f"Document {document_id}",
        source_url=None,
        published_at=None,
        chunk_index=0,
        content="Some retrieved text.",
        score=0.5,
    )


CONTEXT = build_cited_context_chunks([chunk(284, 21), chunk(179, 9), chunk(301, 12)])
BY_ID = {cited.citation_id: cited for cited in CONTEXT}


def answer(*citation_ids: str) -> AnswerWithCitationsResult:
    return AnswerWithCitationsResult(
        answer="An answer citing [S1] and [S3].",
        citations=[
            AnswerCitation(
                citation_id=citation_id,
                source_document_id=0,
                chunk_id=0,
                excerpt=f"Excerpt for {citation_id}.",
            )
            for citation_id in citation_ids
        ],
    )


def response(result: AnswerWithCitationsResult):
    return build_ask_response(
        question="What limits CoWoS capacity?",
        company=None,
        graph_context=[],
        cited_chunks=CONTEXT,
        answer_result=result,
    )


def test_an_exact_source_id_resolves_to_its_chunk():
    assert resolve_cited_chunk("S2", BY_ID).chunk.chunk_id == 179


def test_an_excerpt_number_resolves_to_its_source():
    # The ids DeepSeek Flash returned in R8 for an answer quoting sources twice.
    assert resolve_cited_chunk("S3-1", BY_ID).chunk.chunk_id == 301
    assert resolve_cited_chunk("S3-2", BY_ID).chunk.chunk_id == 301
    assert resolve_cited_chunk("S1.4", BY_ID).chunk.chunk_id == 284


def test_an_excerpt_label_resolves_to_its_source():
    # The same model on the next call labelled excerpts with words instead.
    assert resolve_cited_chunk("S3-die-size", BY_ID).chunk.chunk_id == 301
    assert resolve_cited_chunk("S1-osat", BY_ID).chunk.chunk_id == 284
    assert resolve_cited_chunk("S2_soic", BY_ID).chunk.chunk_id == 179


def test_an_id_naming_no_given_source_resolves_to_nothing():
    assert resolve_cited_chunk("S9", BY_ID) is None
    assert resolve_cited_chunk("S9-1", BY_ID) is None
    # S31 is not an excerpt of S3.
    assert resolve_cited_chunk("S31", BY_ID) is None
    assert resolve_cited_chunk("S3-", BY_ID) is None
    assert resolve_cited_chunk("source 3", BY_ID) is None


def test_sub_numbered_citations_reach_the_response_with_their_own_excerpts():
    citations = response(answer("S3-1", "S3-2", "S1-1")).citations

    assert [(c.source_document_id, c.chunk_id) for c in citations] == [
        (12, 301),
        (12, 301),
        (21, 284),
    ]
    assert [c.excerpt for c in citations] == [
        "Excerpt for S3-1.",
        "Excerpt for S3-2.",
        "Excerpt for S1-1.",
    ]


def test_an_unmatched_citation_is_logged_rather_than_dropped_silently(caplog):
    with caplog.at_level(logging.WARNING, logger="backend.app.services.ask.ask_service"):
        citations = response(answer("S2", "S9")).citations

    assert [c.chunk_id for c in citations] == [179]
    assert "S9" in caplog.text


# The spec the model is given: citation_id names a source, so excerpts from one
# source repeat its id. Stated three ways: the field's description, a list of
# this request's ids in the schema, and a prompt rule.


def citation_id_field(tool: dict) -> dict:
    return tool["input_schema"]["$defs"]["AnswerCitation"]["properties"]["citation_id"]


class RecordingProvider(LLMProvider):
    """Answers as a model following the spec would, and keeps what it was sent."""

    def __init__(self) -> None:
        self.prompt: str | None = None
        self.tool: dict | None = None

    def generate_tool_input(self, *, prompt, tool, tool_name, cache_prefix=None):
        self.prompt = prompt
        self.tool = tool
        return {
            "answer": "An answer citing [S1].",
            "citations": [
                {
                    "citation_id": "S1",
                    "source_document_id": 21,
                    "chunk_id": 284,
                    "excerpt": "Some retrieved text.",
                }
            ],
        }


def test_the_tool_lets_citation_id_name_only_the_sources_given():
    tool = build_answer_with_citations_tool(["S1", "S2", "S3"])

    assert citation_id_field(tool)["enum"] == ["S1", "S2", "S3"]


def test_without_sources_the_tool_leaves_citation_id_open():
    # An empty list would accept nothing. A list set for one request must not
    # reach the next request's tool either.
    build_answer_with_citations_tool(["S1"])

    assert "enum" not in citation_id_field(build_answer_with_citations_tool())
    assert "enum" not in citation_id_field(build_answer_with_citations_tool([]))


def test_citation_id_is_described_as_the_source_id():
    description = citation_id_field(build_answer_with_citations_tool())["description"]

    assert "source the excerpt comes from" in description
    assert "repeat that source's id" in description


def test_the_prompt_says_excerpts_from_one_source_share_its_id():
    prompt = build_answer_with_citations_prompt(
        question="What limits CoWoS capacity?",
        graph_context=[],
        rag_context="[S1] An invented source.",
    )
    rule = next(line for line in prompt.splitlines() if "citation_id" in line)

    assert "Excerpts from the same source repeat that source's id." in rule


def test_ask_offers_exactly_this_requests_source_ids():
    provider = RecordingProvider()

    generate_answer_with_citations(
        question="What limits CoWoS capacity?",
        graph_context=[],
        cited_chunks=CONTEXT,
        provider=provider,
    )

    assert citation_id_field(provider.tool)["enum"] == ["S1", "S2", "S3"]
