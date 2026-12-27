"""Combining a dense and a lexical ranking into a list of documents.

Extracted from the evaluation harness, where it was inline, because two defects
hid in it and neither was reachable by a test without a database. Both produced
plausible numbers rather than errors:

    Fusing across disjoint id spaces
        The lexical side addressed chunks by their offset into its own row order
        while the dense side used chunk row ids, so a chunk both retrievers
        returned entered the fusion as two separate items and its reciprocal
        ranks never summed. RRF exists to reward exactly that agreement, so it
        degraded to interleaving two rankings, which still looks like a ranking.

    Counting documents where the baseline counted chunks
        Collecting fused results until top_k *documents* had been found returned
        around five documents per query where dense retrieval returned three,
        and document-level recall rises with the number of documents returned.
        The advantage measured was in the accounting, not in the retriever.
"""

from collections.abc import Mapping, Sequence

from sqlalchemy.orm import Session

from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.rag.lexical import reciprocal_rank_fusion
from backend.app.rag.lexical_index import get_lexical_index
from backend.app.rag.retrieval import (
    RetrievedChunk,
    load_chunks_by_ids,
    search_document_chunks_by_embedding,
)

# Candidates each ranking contributes, wider than top_k so a chunk only one
# retriever likes can still surface. Measured flat from 15 to 155, so it is not a
# tuned parameter -- but it is a parameter, and at a depth of exactly top_k the
# fusion scored below the dense side on its own.
FUSION_DEPTH_MULTIPLIER = 4


def fuse_chunk_rankings(
    rankings: Sequence[Sequence[int]],
    top_k: int,
) -> list[int]:
    """The leading top_k chunk ids after fusion.

    Every ranking must address chunks by the same id, since fusion recognises a
    chunk two retrievers agree on only by its id matching.

    top_k counts chunks, not documents, because that is what a dense-only
    retriever returns and what the product puts in front of the model.

    The product and the evaluation harness both come through here, so a recall
    figure describes the ranking the product actually serves.
    """

    if top_k <= 0:
        raise ValueError("top_k must be greater than 0")

    return reciprocal_rank_fusion([list(ranking) for ranking in rankings])[:top_k]


def fuse_to_documents(
    rankings: Sequence[Sequence[int]],
    document_of: Mapping[int, int],
    top_k: int,
) -> list[int]:
    """Fuse chunk rankings, then resolve the leading top_k chunks to documents."""

    unknown = {
        chunk_id
        for ranking in rankings
        for chunk_id in ranking
        if chunk_id not in document_of
    }

    if unknown:
        raise KeyError(
            f"No document recorded for chunk ids {sorted(unknown)}. A ranking "
            "addressing chunks by keys absent from document_of is a sign the two "
            "sides are using different id spaces, which silently disables fusion."
        )

    documents: list[int] = []

    for chunk_id in fuse_chunk_rankings(rankings, top_k):
        document_id = document_of[chunk_id]

        if document_id not in documents:
            documents.append(document_id)

    return documents


def search_document_chunks_hybrid(
    *,
    db: Session,
    query: str,
    provider: EmbeddingProvider,
    top_k: int = 5,
) -> list[RetrievedChunk]:
    """Search with one query: its dense and lexical rankings, fused."""

    return search_document_chunks_multi_query(
        db=db,
        queries=[query],
        provider=provider,
        top_k=top_k,
    )


def search_document_chunks_multi_query(
    *,
    db: Session,
    queries: Sequence[str],
    provider: EmbeddingProvider,
    top_k: int = 5,
) -> list[RetrievedChunk]:
    """Search with several queries at once, and fuse everything they find.

    Each query is searched on its own and adds two rankings, dense and lexical.
    All the rankings vote equally in one fusion, so an extra query can lift a
    chunk but cannot blur another query, as joining them into one text would.

    The texts are embedded in one request, so more queries do not mean more
    waiting on the embedding service.
    """

    query_embeddings = provider.embed_texts(list(queries), input_type="query")
    lexical_index = get_lexical_index(db)
    depth = top_k * FUSION_DEPTH_MULTIPLIER

    dense_results: list[list[RetrievedChunk]] = []
    lexical_rankings: list[list[int]] = []

    for query, query_embedding in zip(queries, query_embeddings, strict=True):
        dense_results.append(
            search_document_chunks_by_embedding(
                db=db,
                query_embedding=query_embedding,
                top_k=depth,
            )
        )
        lexical_rankings.append(lexical_index.rank_rows(query, depth))

    # A lone query that shares no word with the corpus has nothing to fuse. Its
    # dense chunks go back as they are, with their similarity scores.
    if len(queries) == 1 and not lexical_rankings[0]:
        return dense_results[0][:top_k]

    dense_rankings = [[chunk.chunk_id for chunk in chunks] for chunks in dense_results]
    fused = fuse_chunk_rankings([*dense_rankings, *lexical_rankings], top_k)

    return load_chunks_by_ids(db=db, chunk_ids=fused)


def shared_chunk_count(rankings: Sequence[Sequence[int]]) -> int:
    """How many chunks appear in more than one ranking.

    Reported per run so that fusion having nothing to fuse is visible. Zero
    across a whole evaluation means the rankings cannot be addressing the same
    chunks, which is how the disjoint-id-space defect stayed hidden.
    """

    if len(rankings) < 2:
        return 0

    seen: set[int] = set()
    shared: set[int] = set()

    for ranking in rankings:
        for chunk_id in set(ranking):
            if chunk_id in seen:
                shared.add(chunk_id)
            seen.add(chunk_id)

    return len(shared)
