"""Measure document-level recall@k for one retrieval configuration.

    .venv/bin/python -m backend.scripts.run_retrieval_eval --config dense --split dev
    .venv/bin/python -m backend.scripts.run_retrieval_eval --config hybrid --graph

Each configuration differs from `dense` in exactly one way, so the gap between
one and the baseline is attributable to that single change. Combining changes
before measuring them individually is what made the earlier prompt work
undecomposable.

    dense         the indexed corpus, dense retrieval only.
    baseline_pre_title
                  the corpus as indexed before titles were embedded. The
                  baseline every reported gain is measured against.
    title         same, over an index whose chunks carry the document title.
    clean_fixed   same, over an index with the boilerplate disclaimer removed
                  from the chunk holding it, boundaries unchanged.
    bm25          the indexed corpus, lexical retrieval only.
    hybrid        the indexed corpus, RRF over the dense and lexical rankings.
                  What Ask runs for a question that names no company.
    title_hybrid  the title index, fused the same way. Two changes rather than
                  one, so it is read against title and hybrid individually --
                  it answers whether the two compose or overlap.

    --graph       what Ask runs for every question. plan_search finds the
                  companies the question names and gives the queries: the plain
                  question, and one more per company with the names of its
                  supply-chain nodes and their neighbours. The product's search
                  runs each query and fuses all the rankings. Both functions are
                  the ones Ask calls, not copies, so --graph goes only with
                  hybrid and the product's own tokenizer.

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
from backend.app.models.document_chunk import DocumentChunk
from backend.app.rag.embeddings import EmbeddingProvider, build_embedding_provider
from backend.app.rag.hybrid import (
    FUSION_DEPTH_MULTIPLIER,
    fuse_to_documents,
    search_document_chunks_multi_query,
    shared_chunk_count,
)
from backend.app.rag.lexical import TOKENIZERS
from backend.app.rag.lexical_index import (
    DEFAULT_TOKENIZER,
    LexicalIndex,
    build_lexical_index,
)
from backend.app.rag.retrieval import (
    search_chunk_variant_by_embedding,
    search_document_chunks_by_embedding,
)
from backend.app.services.ask.ask_service import plan_search
from backend.scripts.retrieval_eval_set import RETRIEVAL_CASES, RetrievalCase
from backend.scripts.retrieval_eval_set_en import HOLDOUT_CASES_EN

CONFIGS = (
    "dense",
    "baseline_pre_title",
    "title",
    "clean_fixed",
    "bm25",
    "hybrid",
    "title_hybrid",
)
# Configurations reading an alternative index rather than document_chunks.
VARIANT_OF = {
    # A copy of document_chunks taken before the title index shipped. Once the
    # indexer writes titles, `dense` measures the new index, and the baseline the
    # resume number is stated against would stop being reproducible.
    "baseline_pre_title": "baseline_pre_title",
    "title": "title",
    "clean_fixed": "clean_fixed",
    "title_hybrid": "title",
}
# Configurations fusing a dense and a lexical ranking.
FUSED = {"hybrid", "title_hybrid"}
DEFAULT_TOP_K = 5


def load_cases(lang: str, split: str) -> list[RetrievalCase]:
    """The questions to measure: Chinese for the 9.x corpus, English since R8.

    Only the holdout split exists in English. The dev and test questions were
    used to choose the configuration in 9.7, so translating them would add a
    development set to a decision already made.
    """

    if lang == "en":
        if split != "holdout":
            raise SystemExit("Only the holdout split has English questions.")

        return list(HOLDOUT_CASES_EN)

    return [case for case in RETRIEVAL_CASES if case.split == split]


def corpus_size(db) -> dict[str, int]:
    return {
        "documents": db.scalar(
            select(func.count(func.distinct(DocumentChunk.source_document_id)))
        )
        or 0,
        "chunks": db.scalar(select(func.count(DocumentChunk.id))) or 0,
    }


class QueryEmbeddingCache(EmbeddingProvider):
    """One query embeds once, ever.

    A provider itself, so the product's own search can read from it.
    """

    def __init__(self, path: Path, provider: EmbeddingProvider) -> None:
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

    def embed_text(self, text: str, *, input_type: str | None = None) -> list[float]:
        return self.cache[text]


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
        rows = lexical.rank_rows(query, top_k)
        document_of = lexical.documents_of(rows)

        return distinct_document_ids(document_of[row_id] for row_id in rows)

    if config in FUSED:
        depth = top_k * FUSION_DEPTH_MULTIPLIER
        # Both sides read the same index; fusing a variant's dense ranking with
        # the baseline's lexical ranking would measure neither configuration.
        dense_chunks = dense_documents(db, config, query_embedding, depth)
        dense_ranking = [chunk.chunk_id for chunk in dense_chunks]
        document_of = {chunk.chunk_id: chunk.source_document_id for chunk in dense_chunks}

        # Addressed by row id, the same key dense retrieval uses.
        lexical_ranking = lexical.rank_rows(query, depth)
        document_of.update(lexical.documents_of(lexical_ranking))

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


def retrieve_as_ask_does(
    db,
    queries: list[str],
    embeddings: QueryEmbeddingCache,
    top_k: int,
) -> list[int]:
    """The search Ask makes, reading its query vectors from the cache."""

    return distinct_documents(
        search_document_chunks_multi_query(
            db=db,
            queries=queries,
            provider=embeddings,
            top_k=top_k,
        )
    )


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
        "--lang",
        choices=("zh", "en"),
        default="zh",
        help="Question language; must match the corpus the database holds.",
    )
    parser.add_argument(
        "--graph",
        action="store_true",
        help="Search the way Ask does: the question, plus one query per company "
        "it names. Needs --config hybrid.",
    )
    parser.add_argument(
        "--tokenizer",
        choices=TOKENIZERS,
        default=DEFAULT_TOKENIZER,
        help="How lexical retrieval turns text into terms; the product's by "
        "default. Ignored by dense configurations, which read vectors.",
    )
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    parser.add_argument("--index-dir", type=Path, default=Path("outputs/eval"))
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    if args.graph and (args.config != "hybrid" or args.tokenizer != DEFAULT_TOKENIZER):
        parser.error(
            "--graph measures Ask, which runs --config hybrid with "
            f"--tokenizer {DEFAULT_TOKENIZER}."
        )

    cases = load_cases(args.lang, args.split)

    if not cases:
        raise SystemExit(f"No retrieval cases in split {args.split!r}.")

    provider = build_embedding_provider()
    embeddings = QueryEmbeddingCache(
        args.index_dir / "query-embeddings.json",
        provider,
    )

    with SessionLocal() as db:
        queries = {
            case.id: plan_search(db, case.query).queries if args.graph else [case.query]
            for case in cases
        }
        # bm25 needs no vectors; every other configuration does.
        if args.config != "bm25":
            embeddings.warm([query for group in queries.values() for query in group])

        lexical = (
            build_lexical_index(
                db,
                variant_name=VARIANT_OF.get(args.config),
                tokenizer=args.tokenizer,
            )
            if args.config in {"bm25"} | FUSED and not args.graph
            else None
        )

        results = []
        # Chunks both retrievers returned, per query. Zero everywhere means
        # fusion had nothing to fuse.
        fusion_overlaps: list[int] = []
        for case in cases:
            if args.graph:
                retrieved = retrieve_as_ask_does(
                    db, queries[case.id], embeddings, args.top_k
                )
            else:
                retrieved = retrieve(
                    db=db,
                    config=args.config,
                    query=case.query,
                    query_embedding=(
                        embeddings.embed_text(case.query)
                        if args.config != "bm25"
                        else []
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
