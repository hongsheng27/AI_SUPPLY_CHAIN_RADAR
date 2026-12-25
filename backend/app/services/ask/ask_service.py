import logging
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.ai.prompts.answer_with_citations import (
    ANSWER_WITH_CITATIONS_TOOL_NAME,
    build_answer_with_citations_prompt,
    build_answer_with_citations_tool,
)
from backend.app.ai.providers.base import LLMProvider
from backend.app.models import Company
from backend.app.rag.context_builder import (
    CitedContextChunk,
    build_cited_context_chunks,
    format_rag_context,
)
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.rag.hybrid import search_document_chunks_hybrid
from backend.app.rag.retrieval import RetrievedChunk
from backend.app.schemas.ask import (
    AnswerWithCitationsResult,
    AskResponse,
    Citation,
    GraphContextItem,
    WhyThisAnswerTrace,
)
from backend.app.schemas.ask import (
    RetrievedChunk as RetrievedChunkSchema,
)
from backend.app.services.graph.company_context import expand_graph_context

logger = logging.getLogger(__name__)


def normalize_text(text: str) -> str:
    return text.casefold().strip()


def detect_company_from_question(db: Session, question: str) -> Company | None:
    normalized_question = normalize_text(question)

    companies = db.execute(select(Company).order_by(Company.name)).scalars().all()

    for company in companies:
        candidates = [
            company.name,
            company.name_en,
            company.ticker,
        ]

        for candidate in candidates:
            if candidate is None:
                continue

            if normalize_text(candidate) in normalized_question:
                return company

    return None


def build_graph_guided_retrieval_query(
    *,
    question: str,
    graph_context: list[GraphContextItem],
) -> str:
    context_names = []
    seen_names = set()

    for item in graph_context:
        if item.name in seen_names:
            continue
        seen_names.add(item.name)
        context_names.append(item.name)

    if not context_names:
        return question

    context_text = "\n".join(f"- {name}" for name in context_names)

    return f"{question}\n\nRelated supply-chain context:\n{context_text}"


def retrieve_graph_guided_chunks(
    *,
    db: Session,
    question: str,
    provider: EmbeddingProvider,
    top_k: int = 5,
) -> tuple[Company | None, list[GraphContextItem], str, list[RetrievedChunk]]:
    company = detect_company_from_question(db, question)
    graph_context = expand_graph_context(db, company) if company else []

    retrieval_query = build_graph_guided_retrieval_query(
        question=question,
        graph_context=graph_context,
    )

    chunks = search_document_chunks_hybrid(
        db=db,
        query=retrieval_query,
        provider=provider,
        top_k=top_k,
    )

    return company, graph_context, retrieval_query, chunks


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
    company: Company | None,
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
        detected_entity=company.name if company else None,
        graph_context_used=[item.relationship for item in graph_context],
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
    company, graph_context, _retrieval_query, chunks = retrieve_graph_guided_chunks(
        db=db,
        question=question,
        provider=embedding_provider,
        top_k=top_k,
    )

    cited_chunks = build_cited_context_chunks(chunks)

    answer_result = generate_answer_with_citations(
        question=question,
        graph_context=graph_context,
        cited_chunks=cited_chunks,
        provider=llm_provider,
    )

    return build_ask_response(
        question=question,
        company=company,
        graph_context=graph_context,
        cited_chunks=cited_chunks,
        answer_result=answer_result,
    )
