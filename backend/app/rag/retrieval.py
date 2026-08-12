from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.source_document import SourceDocument
from backend.app.rag.embeddings import EmbeddingProvider


@dataclass
class RetrievedChunk:
    chunk_id: int
    source_document_id: int
    source_title: str
    source_url: str | None
    published_at: str | None
    chunk_index: int
    content: str
    score: float


def dot_product(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        raise ValueError("Embedding vectors must have the same length")

    return sum(left_value * right_value for left_value, right_value in zip(left, right))


def search_document_chunks_local(
    *,
    db: Session,
    query: str,
    provider: EmbeddingProvider,
    top_k: int = 5,
) -> list[RetrievedChunk]:
    if top_k <= 0:
        raise ValueError("top_k must be greater than 0")

    query_embedding = provider.embed_text(query, input_type="query")

    rows = db.execute(
        select(DocumentChunk, SourceDocument)
        .join(
            SourceDocument,
            SourceDocument.id == DocumentChunk.source_document_id,
        )
        .where(DocumentChunk.embedding.is_not(None))
        .order_by(DocumentChunk.id)
    ).all()

    scored_chunks: list[RetrievedChunk] = []

    for chunk, source_document in rows:
        if chunk.embedding is None:
            continue

        score = dot_product(query_embedding, chunk.embedding)

        scored_chunks.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                source_document_id=source_document.id,
                source_title=source_document.title,
                source_url=source_document.url,
                published_at=source_document.published_at,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                score=score,
            )
        )

    return sorted(
        scored_chunks,
        key=lambda item: item.score,
        reverse=True,
    )[:top_k]


def format_pgvector_literal(vector: list[float]) -> str:
    return "[" + ",".join(str(value) for value in vector) + "]"


def search_document_chunks_pgvector(
    *,
    db: Session,
    query: str,
    provider: EmbeddingProvider,
    top_k: int = 5,
) -> list[RetrievedChunk]:
    """Embed the query, then search. What the product calls."""

    query_embedding = provider.embed_text(query, input_type="query")

    return search_document_chunks_by_embedding(
        db=db,
        query_embedding=query_embedding,
        top_k=top_k,
    )


def search_document_chunks_by_embedding(
    *,
    db: Session,
    query_embedding: list[float],
    top_k: int = 5,
) -> list[RetrievedChunk]:
    """Search with a vector already in hand.

    Split out so the evaluation harness can supply a cached embedding and still
    execute the same SQL the product does. Scoring a query against a
    reimplementation of cosine similarity would measure that reimplementation,
    not the shipped retriever.
    """

    if top_k <= 0:
        raise ValueError("top_k must be greater than 0")

    query_embedding_literal = format_pgvector_literal(query_embedding)

    rows = db.execute(
        text(
            """
            SELECT
                document_chunks.id AS chunk_id,
                document_chunks.source_document_id AS source_document_id,
                source_documents.title AS source_title,
                source_documents.url AS source_url,
                source_documents.published_at AS published_at,
                document_chunks.chunk_index AS chunk_index,
                document_chunks.content AS content,
                document_chunks.embedding <=> CAST(:query_embedding AS vector) AS distance
            FROM document_chunks
            JOIN source_documents
                ON source_documents.id = document_chunks.source_document_id
            WHERE document_chunks.embedding IS NOT NULL
            ORDER BY document_chunks.embedding <=> CAST(:query_embedding AS vector)
            LIMIT :top_k
            """
        ),
        {
            "query_embedding": query_embedding_literal,
            "top_k": top_k,
        },
    ).mappings()

    retrieved_chunks: list[RetrievedChunk] = []

    for row in rows:
        distance = float(row["distance"])

        retrieved_chunks.append(
            RetrievedChunk(
                chunk_id=row["chunk_id"],
                source_document_id=row["source_document_id"],
                source_title=row["source_title"],
                source_url=row["source_url"],
                published_at=row["published_at"],
                chunk_index=row["chunk_index"],
                content=row["content"],
                score=1.0 - distance,
            )
        )

    return retrieved_chunks


def load_chunks_by_ids(
    *,
    db: Session,
    chunk_ids: list[int],
) -> list[RetrievedChunk]:
    """Fetch chunks in the order asked for, with no score.

    What a fused ranking needs: fusion decided the order from two rankings, so
    there is no single similarity to report and score is left at zero rather than
    quoting one side's number as if it were the reason.
    """

    if not chunk_ids:
        return []

    rows = db.execute(
        select(DocumentChunk, SourceDocument)
        .join(SourceDocument, SourceDocument.id == DocumentChunk.source_document_id)
        .where(DocumentChunk.id.in_(chunk_ids))
    ).all()

    by_id = {
        chunk.id: RetrievedChunk(
            chunk_id=chunk.id,
            source_document_id=source_document.id,
            source_title=source_document.title,
            source_url=source_document.url,
            published_at=source_document.published_at,
            chunk_index=chunk.chunk_index,
            content=chunk.content,
            score=0.0,
        )
        for chunk, source_document in rows
    }

    return [by_id[chunk_id] for chunk_id in chunk_ids if chunk_id in by_id]


def search_chunk_variant_by_embedding(
    *,
    db: Session,
    variant_name: str,
    query_embedding: list[float],
    top_k: int = 5,
) -> list[RetrievedChunk]:
    """Search an alternative index of the same corpus.

    Deliberately the same SQL shape as the production search above, against
    document_chunk_variants instead of document_chunks. Keeping variants in
    Postgres means an ablation measures pgvector's ranking rather than a
    reimplementation of it, and a variant that wins can be promoted by changing
    what the indexer writes rather than by porting a separate code path.

    chunk_id carries the variant row id, since a variant may re-chunk and its
    rows need not correspond to production chunks.
    """

    if top_k <= 0:
        raise ValueError("top_k must be greater than 0")

    query_embedding_literal = format_pgvector_literal(query_embedding)

    rows = db.execute(
        text(
            """
            SELECT
                document_chunk_variants.id AS chunk_id,
                document_chunk_variants.source_document_id AS source_document_id,
                source_documents.title AS source_title,
                source_documents.url AS source_url,
                source_documents.published_at AS published_at,
                document_chunk_variants.chunk_index AS chunk_index,
                document_chunk_variants.content AS content,
                document_chunk_variants.embedding
                    <=> CAST(:query_embedding AS vector) AS distance
            FROM document_chunk_variants
            JOIN source_documents
                ON source_documents.id = document_chunk_variants.source_document_id
            WHERE document_chunk_variants.variant_name = :variant_name
              AND document_chunk_variants.embedding IS NOT NULL
            ORDER BY document_chunk_variants.embedding
                <=> CAST(:query_embedding AS vector)
            LIMIT :top_k
            """
        ),
        {
            "variant_name": variant_name,
            "query_embedding": query_embedding_literal,
            "top_k": top_k,
        },
    ).mappings()

    return [
        RetrievedChunk(
            chunk_id=row["chunk_id"],
            source_document_id=row["source_document_id"],
            source_title=row["source_title"],
            source_url=row["source_url"],
            published_at=row["published_at"],
            chunk_index=row["chunk_index"],
            content=row["content"],
            score=1.0 - float(row["distance"]),
        )
        for row in rows
    ]
