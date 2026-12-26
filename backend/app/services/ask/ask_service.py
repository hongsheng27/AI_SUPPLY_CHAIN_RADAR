import logging
import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from backend.app.ai.prompts.answer_with_citations import (
    ANSWER_WITH_CITATIONS_TOOL_NAME,
    build_answer_with_citations_prompt,
    build_answer_with_citations_tool,
)
from backend.app.ai.providers.base import LLMProvider
from backend.app.rag.context_builder import (
    CitedContextChunk,
    build_cited_context_chunks,
    format_rag_context,
)
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.rag.hybrid import search_document_chunks_multi_query
from backend.app.schemas.ask import (
    AnswerWithCitationsResult,
    AskResponse,
    Citation,
    GraphContextItem,
    GraphContextKind,
    WhyThisAnswerTrace,
)
from backend.app.schemas.ask import (
    RetrievedChunk as RetrievedChunkSchema,
)
from backend.app.services.graph.company_context import (
    english_name,
    expand_graph_context,
)
from backend.app.services.graph.entity_resolution import (
    CompanyResolver,
    detect_companies_in_text,
)

logger = logging.getLogger(__name__)


# What a company's own search adds to the question. Not its name, which the
# question already has, and not its peers: naming competitors would search for
# the competitors.
SEARCHED_KINDS = (
    GraphContextKind.EXPOSED_NODE,
    GraphContextKind.UPSTREAM_NODE,
    GraphContextKind.DOWNSTREAM_NODE,
    GraphContextKind.RELATED_NODE,
)


@dataclass(frozen=True)
class SearchPlan:
    """What the graph knows about a question, and what to search for."""

    # English names, in the order the question mentions them.
    companies: list[str]
    # Every company's graph context, each item once.
    graph_context: list[GraphContextItem]
    # The question itself, then one query per company, each text once.
    queries: list[str]


def build_company_query(
    question: str,
    company_context: list[GraphContextItem],
) -> str:
    """The question plus the names of one company's nodes and their neighbours.

    A company the graph links to no node adds nothing to the question.
    """

    node_names = dict.fromkeys(
        item.name for item in company_context if item.kind in SEARCHED_KINDS
    )

    if not node_names:
        return question

    context_text = "\n".join(f"- {name}" for name in node_names)

    return f"{question}\n\nRelated supply-chain context:\n{context_text}"


def plan_search(db: Session, question: str) -> SearchPlan:
    """Find the companies a question names, and decide what to search for.

    The plain question is always searched by itself, so the graph adds votes to
    its results instead of replacing them. A question that names no company is
    that one search.
    """

    companies = detect_companies_in_text(CompanyResolver(db), question)
    graph_context: list[GraphContextItem] = []
    queries = [question]

    for company in companies:
        company_context = expand_graph_context(db, company, english_names=True)

        # Companies on the same node repeat its links.
        for item in company_context:
            if item not in graph_context:
                graph_context.append(item)

        # They would also search for the same text, which would then vote twice.
        query = build_company_query(question, company_context)

        if query not in queries:
            queries.append(query)

    return SearchPlan(
        companies=[english_name(company) for company in companies],
        graph_context=graph_context,
        queries=queries,
    )


def generate_answer_with_citations(
    *,
    question: str,
    graph_context: list[GraphContextItem],
    cited_chunks: list[CitedContextChunk],
    provider: LLMProvider,
) -> AnswerWithCitationsResult:
    rag_context = format_rag_context(cited_chunks)

    raw_result = provider.generate_tool_input(
        prompt=build_answer_with_citations_prompt(
            question=question,
            graph_context=graph_context,
            rag_context=rag_context,
        ),
        tool=build_answer_with_citations_tool(
            [cited_chunk.citation_id for cited_chunk in cited_chunks]
        ),
        tool_name=ANSWER_WITH_CITATIONS_TOOL_NAME,
    )
    return AnswerWithCitationsResult.model_validate(raw_result)


# A source quoted more than once comes back labelled per excerpt: S3-1, S3-2 on
# one call and S3-die-size, S1-osat on the next (DeepSeek Flash, R8). The label
# varies, so the rule keys on the shape: a source id, then a separator, then
# anything. Without a separator nothing is stripped, so S31 never becomes S3.
LABELLED_EXCERPT = re.compile(r"^(S\d+)[-._:/ ].+$")


def resolve_cited_chunk(
    citation_id: str,
    cited_chunk_by_id: dict[str, CitedContextChunk],
) -> CitedContextChunk | None:
    """The context chunk a citation names, or None if it names none.

    Matching only the exact id dropped every citation of an answer that quoted
    each source several times -- silently, so the answer reached the user
    citing [S1]..[S5] with no sources attached.
    """

    exact = cited_chunk_by_id.get(citation_id)

    if exact is not None:
        return exact

    labelled = LABELLED_EXCERPT.match(citation_id)

    if labelled is None:
        return None

    return cited_chunk_by_id.get(labelled.group(1))


def build_ask_response(
    *,
    question: str,
    companies: list[str],
    graph_context: list[GraphContextItem],
    cited_chunks: list[CitedContextChunk],
    answer_result: AnswerWithCitationsResult,
) -> AskResponse:
    cited_chunk_by_id = {
        cited_chunk.citation_id: cited_chunk for cited_chunk in cited_chunks
    }

    citations: list[Citation] = []
    for answer_citation in answer_result.citations:
        cited_chunk = resolve_cited_chunk(
            answer_citation.citation_id, cited_chunk_by_id
        )

        if cited_chunk is None:
            logger.warning(
                "Dropped citation %r: it names none of the sources given (%s).",
                answer_citation.citation_id,
                ", ".join(cited_chunk_by_id),
            )
            continue

        chunk = cited_chunk.chunk
        citations.append(
            Citation(
                source_document_id=chunk.source_document_id,
                chunk_id=chunk.chunk_id,
                title=chunk.source_title,
                url=chunk.source_url,
                excerpt=answer_citation.excerpt,
            )
        )

    retrieved_chunks = [
        RetrievedChunkSchema(
            chunk_id=cited_chunk.chunk.chunk_id,
            source_document_id=cited_chunk.chunk.source_document_id,
            title=cited_chunk.chunk.source_title,
            score=cited_chunk.chunk.score,
            content_preview=" ".join(cited_chunk.chunk.content.split())[:240],
        )
        for cited_chunk in cited_chunks
    ]

    trace = WhyThisAnswerTrace(
        detected_companies=companies,
        # Items can share a line: every company is a "question subject", and two
        # companies at the two ends of one link both list it.
        graph_context_used=list(
            dict.fromkeys(item.relationship for item in graph_context)
        ),
        retrieved_sources=[
            cited_chunk.chunk.source_title for cited_chunk in cited_chunks
        ],
        chunks_used=[cited_chunk.chunk.chunk_id for cited_chunk in cited_chunks],
    )

    return AskResponse(
        question=question,
        answer=answer_result.answer,
        citations=citations,
        confidence=answer_result.confidence,
        missing_information=answer_result.missing_information,
        graph_context_used=graph_context,
        retrieved_chunks=retrieved_chunks,
        why_this_answer=trace,
    )


def answer_question(
    *,
    db: Session,
    question: str,
    embedding_provider: EmbeddingProvider,
    llm_provider: LLMProvider,
    top_k: int = 5,
) -> AskResponse:
    plan = plan_search(db, question)

    chunks = search_document_chunks_multi_query(
        db=db,
        queries=plan.queries,
        provider=embedding_provider,
        top_k=top_k,
    )

    cited_chunks = build_cited_context_chunks(chunks)

    answer_result = generate_answer_with_citations(
        question=question,
        graph_context=plan.graph_context,
        cited_chunks=cited_chunks,
        provider=llm_provider,
    )

    return build_ask_response(
        question=question,
        companies=plan.companies,
        graph_context=plan.graph_context,
        cited_chunks=cited_chunks,
        answer_result=answer_result,
    )
