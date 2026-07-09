import argparse

from backend.app.core.database import SessionLocal
from backend.app.rag.embeddings import (
    EmbeddingProvider,
    MockEmbeddingProvider,
    VoyageEmbeddingProvider,
)

from backend.app.rag.retrieval import (
    search_document_chunks_local,
    search_document_chunks_pgvector,
)


def format_preview(content: str, max_length: int = 240) -> str:
    normalized = " ".join(content.split())

    if len(normalized) <= max_length:
        return normalized

    return normalized[:max_length] + "..."


def build_embedding_provider(provider_name: str) -> EmbeddingProvider:
    if provider_name == "mock":
        return MockEmbeddingProvider()

    if provider_name == "voyage":
        return VoyageEmbeddingProvider()

    raise ValueError(f"Unsupported embedding provider: {provider_name}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Search embedded DocumentChunk rows with a query."
    )
    parser.add_argument(
        "--provider",
        choices=["mock", "voyage"],
        default="mock",
        help="Embedding provider to use. Default: mock.",
    )
    parser.add_argument(
        "--backend",
        choices=["local", "pgvector"],
        default="pgvector",
        help="Retrieval backend to use. Default: pgvector.",
    )
    parser.add_argument(
        "query",
        help="Natural language search query.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
        help="Number of chunks to return. Default: 5.",
    )
    args = parser.parse_args()

    provider = build_embedding_provider(args.provider)

    db = SessionLocal()
    try:
        if args.backend == "local":
            results = search_document_chunks_local(
                db=db,
                query=args.query,
                provider=provider,
                top_k=args.top_k,
            )
        else:
            results = search_document_chunks_pgvector(
                db=db,
                query=args.query,
                provider=provider,
                top_k=args.top_k,
            )

        print(f"Query: {args.query}")
        print(f"Results: {len(results)}")
        print(f"Backend: {args.backend}")

        for rank, result in enumerate(results, start=1):
            print()
            print(f"#{rank} score={result.score:.4f}")
            print(
                f"chunk_id={result.chunk_id} "
                f"source_document_id={result.source_document_id} "
                f"chunk_index={result.chunk_index}"
            )
            print(f"title={result.source_title}")

            if result.source_url:
                print(f"url={result.source_url}")

            if result.published_at:
                print(f"published_at={result.published_at}")

            print(f"content={format_preview(result.content)}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
