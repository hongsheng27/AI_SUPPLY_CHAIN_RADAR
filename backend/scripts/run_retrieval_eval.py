"""Measure document-level recall@k for one retrieval configuration.

    .venv/bin/python -m backend.scripts.run_retrieval_eval --config dense --split dev
    .venv/bin/python -m backend.scripts.run_retrieval_eval --config hybrid --graph

Each configuration differs from `dense` in exactly one way, so the gap between
one and the baseline is attributable to that single change. Combining changes
before measuring them individually is what made the earlier prompt work
undecomposable.

    dense         the indexed corpus, dense retrieval. The baseline.
    title         same, over an index whose chunks carry the document title.
    clean_fixed   same, over an index with the boilerplate disclaimer removed
                  from the chunk holding it, boundaries unchanged.
    bm25          the indexed corpus, lexical retrieval only.
    hybrid        the indexed corpus, RRF over the dense and lexical rankings.
    title_hybrid  the title index, fused the same way. Two changes rather than
                  one, so it is read against title and hybrid individually --
                  it answers whether the two compose or overlap.

    --graph       orthogonal to the above: expands the query with supply-chain
                  context before retrieving, which is what the product does.

Dense retrieval always runs through the product's own pgvector SQL, and variants
live in the database for the same reason, so the harness measures the shipped
retriever rather than a reimplementation. Query embeddings are cached because the
Voyage account is on the free tier at 3 requests per minute.

Every configuration returns top_k chunks and deduplicates them to documents.
A configuration returning top_k *documents* instead would score higher for
reasons having nothing to do with retrieval, so the harness asserts it.

Recorded with every result: corpus size, case count and documents per query. A recall figure means
nothing without the pool it searched, and one case in a 34-case split is worth
2.9 points, so smaller differences are not interpretable.
"""

import argparse
import json
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select

from backend.app.core.database import SessionLocal
from backend.app.models.company import Company
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.document_chunk_variant import DocumentChunkVariant
from backend.app.rag.embeddings import build_embedding_provider
from backend.app.rag.hybrid import fuse_to_documents, shared_chunk_count
from backend.app.rag.lexical import (
    DEFAULT_TOKENIZER,
    TOKENIZERS,
    BM25Index,
    register_domain_words,
)
from backend.app.rag.retrieval import (
    search_chunk_variant_by_embedding,
    search_document_chunks_by_embedding,
)
from backend.app.services.ask_service import (
    build_graph_guided_retrieval_query,
    detect_company_from_question,
    expand_graph_context,
)
from backend.scripts.retrieval_eval_set import RETRIEVAL_CASES, RetrievalCase

CONFIGS = ("dense", "title", "clean_fixed", "bm25", "hybrid", "title_hybrid")
# Configurations reading an alternative index rather than document_chunks.
VARIANT_OF = {
    "title": "title",
    "clean_fixed": "clean_fixed",
    "title_hybrid": "title",
}
# Configurations fusing a dense and a lexical ranking.
FUSED = {"hybrid", "title_hybrid"}
DEFAULT_TOP_K = 5
# Candidates each ranking contributes to the fusion. Wider than top_k so a
# document only one retriever likes can still surface.
FUSION_DEPTH_MULTIPLIER = 4


def corpus_size(db) -> dict[str, int]:
    return {
        "documents": db.scalar(
            select(func.count(func.distinct(DocumentChunk.source_document_id)))
        )
        or 0,
        "chunks": db.scalar(select(func.count(DocumentChunk.id))) or 0,
    }


class QueryEmbeddingCache:
    """One query embeds once, ever."""

    def __init__(self, path: Path, provider) -> None:
        self.path = path
        self.provider = provider
        self.cache: dict[str, list[float]] = {}
        self.api_calls = 0

        if path.exists():
            self.cache = json.loads(path.read_text(encoding="utf-8"))

    def warm(self, queries: list[str]) -> None:
        missing = sorted({query for query in queries if query not in self.cache})

        if not missing:
            return

        print(f"embedding {len(missing)} uncached queries")
        vectors = self.provider.embed_texts(missing, input_type="query")
        self.api_calls = len(missing)

        for query, vector in zip(missing, vectors):
            self.cache[query] = vector

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.cache), encoding="utf-8")

    def get(self, query: str) -> list[float]:
        return self.cache[query]


class LexicalIndex:
    """BM25 over the corpus text, with each entry's source document alongside."""

    def __init__(
        self,
        db,
        variant_name: str | None = None,
        tokenizer: str = DEFAULT_TOKENIZER,
    ) -> None:
        if tokenizer == "jieba":
            # The company table, so the segmenter does not split a name the
            # product already knows. Curated rows only -- never model output.
            names = db.scalars(select(Company.name)).all()
            print(f"segmenter: registered {register_domain_words(names)} names")

        if variant_name is None:
            rows = db.execute(
                select(
                    DocumentChunk.id,
                    DocumentChunk.source_document_id,
                    DocumentChunk.content,
                ).order_by(DocumentChunk.id)
            ).all()
        else:
            rows = db.execute(
                select(
                    DocumentChunkVariant.id,
                    DocumentChunkVariant.source_document_id,
                    DocumentChunkVariant.content,
                )
                .where(DocumentChunkVariant.variant_name == variant_name)
                .order_by(DocumentChunkVariant.id)
            ).all()

        # The row id, because fusion has to recognise a chunk both retrievers
        # returned. Dense retrieval addresses chunks by this same id.
        self.row_ids = [row[0] for row in rows]
        self.document_ids = [row[1] for row in rows]
        self.index = BM25Index.build([row[2] for row in rows], mode=tokenizer)

    def rank(self, query: str) -> list[int]:
        return self.index.rank(query)

    def documents(self, positions: list[int], top_k: int) -> list[int]:
        return distinct_document_ids(
            self.document_ids[position] for position in positions[:top_k]
        )


def graph_expanded_query(db, question: str) -> str:
    """The query string the product retrieves with when graph guidance is on.

    A question naming no company the graph knows comes back unchanged, so the
    expansion is inert for it.
    """

    company = detect_company_from_question(db, question)

    if company is None:
        return question

    return build_graph_guided_retrieval_query(
        question=question,
        graph_context=expand_graph_context(db, company),
    )


def distinct_document_ids(document_ids: Iterable[int]) -> list[int]:
    """Deduplicate, order preserved.

    Every configuration resolves its top_k chunks to documents through this one
    function, so a gap between two configurations can never come from one of
    them counting documents where the other counted chunks.
    """

    documents: list[int] = []

    for document_id in document_ids:
        if document_id not in documents:
            documents.append(document_id)

    return documents


def distinct_documents(chunks) -> list[int]:
    return distinct_document_ids(chunk.source_document_id for chunk in chunks)


def dense_documents(db, config: str, query_embedding: list[float], top_k: int):
    variant = VARIANT_OF.get(config)

    if variant is None:
        return search_document_chunks_by_embedding(
            db=db,
            query_embedding=query_embedding,
            top_k=top_k,
        )

    return search_chunk_variant_by_embedding(
        db=db,
        variant_name=variant,
        query_embedding=query_embedding,
        top_k=top_k,
    )


def retrieve(
    db,
    config: str,
    query: str,
    query_embedding: list[float],
    lexical: LexicalIndex | None,
    top_k: int,
    fusion_overlaps: list[int],
) -> list[int]:
    if config == "bm25":
        return lexical.documents(lexical.rank(query), top_k)

    if config in FUSED:
        depth = top_k * FUSION_DEPTH_MULTIPLIER
        # Both sides read the same index; fusing a variant's dense ranking with
        # the baseline's lexical ranking would measure neither configuration.
        dense_chunks = dense_documents(db, config, query_embedding, depth)
        dense_ranking = [chunk.chunk_id for chunk in dense_chunks]
        document_of = {chunk.chunk_id: chunk.source_document_id for chunk in dense_chunks}

        lexical_ranking = []
        for position in lexical.rank(query)[:depth]:
            # Addressed by row id, the same key dense retrieval uses.
            row_id = lexical.row_ids[position]
            lexical_ranking.append(row_id)
            document_of[row_id] = lexical.document_ids[position]

        rankings = [dense_ranking, lexical_ranking]
        overlap = shared_chunk_count(rankings)

        if overlap == 0 and dense_ranking and lexical_ranking:
            raise AssertionError(
                f"Neither retriever returned a chunk the other did, out of "
                f"{len(dense_ranking)} dense and {len(lexical_ranking)} lexical "
                "candidates over a 156-chunk corpus. Fusion has nothing to fuse, "
                "which is what addressing chunks by two different id spaces looks "
                "like -- and it degrades RRF to interleaving without raising an "
                "error anywhere else."
            )

        fusion_overlaps.append(overlap)

        return fuse_to_documents(rankings, document_of, top_k)

    return distinct_documents(dense_documents(db, config, query_embedding, top_k))


def document_recall(retrieved: list[int], expected: tuple[int, ...]) -> float:
    if not expected:
        raise ValueError(
            "A retrieval case needs at least one expected document. Questions "
            "the corpus cannot answer belong in the unanswerable set, where the "
            "behaviour to check is an honest refusal rather than recall."
        )

    return len(set(retrieved) & set(expected)) / len(expected)


def summarize(results: list[dict], **context) -> dict:
    by_type: dict[str, list[float]] = {}
    for result in results:
        by_type.setdefault(result["query_type"], []).append(result["document_recall"])

    recalls = [result["document_recall"] for result in results]

    return {
        **context,
        "cases": len(results),
        "document_recall_at_k": sum(recalls) / len(recalls),
        "hit_rate": sum(result["hit"] for result in results) / len(results),
        # Total hits over total expected. Weights a case expecting three
        # documents three times, where document_recall_at_k weights every case
        # equally, so the two disagree exactly when the gain sits in
        # multi-document cases.
        "micro_recall_at_k": round(
            sum(
                len(set(result["retrieved_document_ids"]) & set(result["expected_document_ids"]))
                for result in results
            )
            / sum(len(result["expected_document_ids"]) for result in results),
            4,
        ),
        "documents_per_query": round(
            sum(len(result["retrieved_document_ids"]) for result in results)
            / len(results),
            2,
        ),
        "by_query_type": {
            name: round(sum(values) / len(values), 4)
            for name, values in sorted(by_type.items())
        },
        "measured_at": datetime.now(UTC).isoformat(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Measure document-level recall@k for one configuration."
    )
    parser.add_argument("--config", choices=CONFIGS, default="dense")
    parser.add_argument("--split", choices=("dev", "test", "holdout"), default="dev")
    parser.add_argument(
        "--graph",
        action="store_true",
        help="Expand the query with supply-chain context first, as the product does.",
    )
    parser.add_argument(
        "--tokenizer",
        choices=TOKENIZERS,
        default=DEFAULT_TOKENIZER,
        help="How lexical retrieval turns text into terms. Ignored by dense "
        "configurations, which read vectors.",
    )
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    parser.add_argument("--index-dir", type=Path, default=Path("outputs/eval"))
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    cases: list[RetrievalCase] = [
        case for case in RETRIEVAL_CASES if case.split == args.split
    ]

    if not cases:
        raise SystemExit(f"No retrieval cases in split {args.split!r}.")

    provider = build_embedding_provider()
    embeddings = QueryEmbeddingCache(
        args.index_dir / "query-embeddings.json",
        provider,
    )

    with SessionLocal() as db:
        resolved = {
            case.id: (graph_expanded_query(db, case.query) if args.graph else case.query)
            for case in cases
        }
        # bm25 needs no vectors; every other configuration does.
        if args.config != "bm25":
            embeddings.warm(sorted(set(resolved.values())))

        lexical = (
            LexicalIndex(
                db,
                variant_name=VARIANT_OF.get(args.config),
                tokenizer=args.tokenizer,
            )
            if args.config in {"bm25"} | FUSED
            else None
        )

        results = []
        # Chunks both retrievers returned, per query. Zero everywhere means
        # fusion had nothing to fuse.
        fusion_overlaps: list[int] = []
        for case in cases:
            query = resolved[case.id]
            retrieved = retrieve(
                db=db,
                config=args.config,
                query=query,
                query_embedding=(
                    embeddings.get(query) if args.config != "bm25" else []
                ),
                lexical=lexical,
                top_k=args.top_k,
                fusion_overlaps=fusion_overlaps,
            )
            if len(retrieved) > args.top_k:
                raise AssertionError(
                    f"{args.config} returned {len(retrieved)} documents for "
                    f"top_k={args.top_k}. Every configuration must resolve the "
                    "same number of chunks, or the comparison rewards whichever "
                    "one returns more."
                )

            recall = document_recall(retrieved, case.expected_document_ids)

            results.append(
                {
                    "id": case.id,
                    "query": case.query,
                    "query_type": case.query_type,
                    "expected_document_ids": list(case.expected_document_ids),
                    "retrieved_document_ids": retrieved,
                    "document_recall": recall,
                    "hit": recall > 0,
                }
            )

        summary = summarize(
            results,
            config=args.config + ("+graph" if args.graph else ""),
            tokenizer=args.tokenizer if args.config in {"bm25"} | FUSED else None,
            split=args.split,
            top_k=args.top_k,
            embedding_provider=provider.__class__.__name__,
            corpus=corpus_size(db),
            query_api_calls=embeddings.api_calls,
            fused_chunks_in_common=(
                round(sum(fusion_overlaps) / len(fusion_overlaps), 2)
                if fusion_overlaps
                else None
            ),
        )

    print(f"{'id':6}{'type':16}{'recall':>7}  expected -> retrieved")
    for result in results:
        print(
            f"{result['id']:6}{result['query_type']:16}"
            f"{result['document_recall']:>7.2f}  "
            f"{result['expected_document_ids']} -> {result['retrieved_document_ids']}"
        )

    print()
    for key, value in summary.items():
        print(f"{key}: {value}")

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(
                {"summary": summary, "results": results},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"\nwritten: {args.out}")


if __name__ == "__main__":
    main()
