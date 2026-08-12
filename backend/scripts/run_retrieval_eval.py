"""Measure recall@k for one retrieval configuration.

    .venv/bin/python -m backend.scripts.run_retrieval_eval --config dense --split dev

Every setting that changes a score is a CLI parameter, so an earlier
configuration stays reproducible after a later one lands. Query embeddings are
cached on disk because the Voyage account is on the free tier at 3 requests per
minute, which would otherwise make each run a several-minute wait.

Recorded with every result: the corpus size. A recall figure is only meaningful
paired with the pool it searched -- 0.875 over 20 documents and 0.875 over 200
are not the same achievement, and the corpus here grows over time.

Retrieval runs through the product's own SQL. `pgvector` executes the ranking so
the harness measures the shipped retriever rather than a reimplementation of it;
the cache only supplies the query vector. The `dense_inmemory` configuration
computes cosine in Python instead, and exists solely to be compared against
`dense` -- later units score file-based variant indexes that never enter the
database, and that path has to be validated against the real one before its
numbers mean anything.
"""

import argparse
import json
import math
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select

from backend.app.core.database import SessionLocal
from backend.app.models.document_chunk import DocumentChunk
from backend.app.rag.embeddings import build_embedding_provider
from backend.app.rag.retrieval import search_document_chunks_by_embedding
from backend.scripts.retrieval_eval_set import RETRIEVAL_CASES, RetrievalCase

# document-level recall@5 was declared the headline metric before any
# measurement was taken, so it cannot be swapped for a better-looking
# definition afterwards. chunk-level is reported alongside where labels allow.
DEFAULT_TOP_K = 5


def cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))

    if left_norm == 0 or right_norm == 0:
        return 0.0

    return dot / (left_norm * right_norm)


def load_indexed_chunks() -> list[dict]:
    with SessionLocal() as db:
        rows = db.scalars(
            select(DocumentChunk)
            .where(DocumentChunk.embedding.is_not(None))
            .order_by(DocumentChunk.id)
        ).all()

        return [
            {
                "source_document_id": row.source_document_id,
                "chunk_index": row.chunk_index,
                "content": row.content,
                "embedding": list(row.embedding),
            }
            for row in rows
        ]


def corpus_size() -> dict[str, int]:
    """The pool a recall figure was measured against."""

    with SessionLocal() as db:
        return {
            "documents": db.scalar(
                select(func.count(func.distinct(DocumentChunk.source_document_id)))
            )
            or 0,
            "chunks": db.scalar(select(func.count(DocumentChunk.id))) or 0,
        }


class QueryEmbeddingCache:
    """One query embeds once, ever.

    The same query and model always give the same vector, and the free-tier
    limit is 3 requests per minute, so caching turns a several-minute run into a
    sub-second one.
    """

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


def rank_dense(chunks: list[dict], query_embedding: list[float]) -> list[int]:
    scored = [
        (position, cosine(query_embedding, chunk["embedding"]))
        for position, chunk in enumerate(chunks)
    ]

    return [position for position, _ in sorted(scored, key=lambda item: -item[1])]


def retrieved_documents(
    chunks: list[dict],
    positions: list[int],
    top_k: int,
) -> list[int]:
    """Distinct source documents covered by the top-k chunks, in rank order."""

    documents: list[int] = []

    for position in positions[:top_k]:
        document_id = chunks[position]["source_document_id"]
        if document_id not in documents:
            documents.append(document_id)

    return documents


def document_recall(
    retrieved: list[int],
    expected: tuple[int, ...],
) -> float:
    if not expected:
        raise ValueError(
            "A retrieval case needs at least one expected document. Questions "
            "the corpus cannot answer belong in the unanswerable set, where the "
            "behaviour to check is an honest refusal rather than recall."
        )

    return len(set(retrieved) & set(expected)) / len(expected)


def documents_via_pgvector(
    db,
    query_embedding: list[float],
    top_k: int,
) -> list[int]:
    """The product's path: same SQL, same ordering, cached vector."""

    documents: list[int] = []

    for chunk in search_document_chunks_by_embedding(
        db=db,
        query_embedding=query_embedding,
        top_k=top_k,
    ):
        if chunk.source_document_id not in documents:
            documents.append(chunk.source_document_id)

    return documents


def evaluate_case(
    case: RetrievalCase,
    config: str,
    db,
    chunks: list[dict],
    embeddings: QueryEmbeddingCache,
    top_k: int,
) -> dict:
    query_embedding = embeddings.get(case.query)

    if config == "dense":
        retrieved = documents_via_pgvector(db, query_embedding, top_k)
    else:
        positions = rank_dense(chunks, query_embedding)
        retrieved = retrieved_documents(chunks, positions, top_k)

    recall = document_recall(retrieved, case.expected_document_ids)

    return {
        "id": case.id,
        "query": case.query,
        "query_type": case.query_type,
        "expected_document_ids": list(case.expected_document_ids),
        "retrieved_document_ids": retrieved,
        "document_recall": recall,
        "hit": recall > 0,
    }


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
        "by_query_type": {
            name: sum(values) / len(values) for name, values in by_type.items()
        },
        "measured_at": datetime.now(UTC).isoformat(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Measure document-level recall@k for one configuration."
    )
    parser.add_argument(
        "--config",
        choices=("dense", "dense_inmemory"),
        default="dense",
        help="dense runs the product's pgvector SQL; dense_inmemory computes "
        "cosine in Python and exists to be compared against it.",
    )
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    parser.add_argument("--index-dir", type=Path, default=Path("outputs/eval"))
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    cases = [case for case in RETRIEVAL_CASES if case.split == args.split]

    if not cases:
        raise SystemExit(f"No retrieval cases in split {args.split!r}.")

    provider = build_embedding_provider()
    chunks = load_indexed_chunks() if args.config == "dense_inmemory" else []

    embeddings = QueryEmbeddingCache(
        args.index_dir / "query-embeddings.json",
        provider,
    )
    embeddings.warm([case.query for case in cases])

    with SessionLocal() as db:
        results = [
            evaluate_case(case, args.config, db, chunks, embeddings, args.top_k)
            for case in cases
        ]

    summary = summarize(
        results,
        config=args.config,
        split=args.split,
        top_k=args.top_k,
        embedding_provider=provider.__class__.__name__,
        corpus=corpus_size(),
        query_api_calls=embeddings.api_calls,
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
            json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nwritten: {args.out}")


if __name__ == "__main__":
    main()
