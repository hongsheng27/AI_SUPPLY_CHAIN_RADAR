import argparse

from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.rag.embeddings import (
    EmbeddingProvider,
    MockEmbeddingProvider,
    VoyageEmbeddingProvider,
)
from backend.app.services.ask.ask_service import answer_question


def build_embedding_provider(provider_name: str) -> EmbeddingProvider:
    if provider_name == "mock":
        return MockEmbeddingProvider(dimensions=1024)

    if provider_name == "voyage":
        return VoyageEmbeddingProvider()

    raise ValueError(f"Unsupported embedding provider: {provider_name}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ask a graph-guided RAG question with citations."
    )
    parser.add_argument(
        "question",
        help="Supply-chain research question to answer.",
    )
    parser.add_argument(
        "--embedding-provider",
        choices=["mock", "voyage"],
        default="voyage",
        help="Embedding provider to use for retrieval. Default: voyage.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
        help="Number of chunks to retrieve. Default: 5.",
    )
    args = parser.parse_args()

    embedding_provider = build_embedding_provider(args.embedding_provider)
    llm_provider = build_llm_provider(read_only=True)

    db = SessionLocal()
    try:
        response = answer_question(
            db=db,
            question=args.question,
            embedding_provider=embedding_provider,
            llm_provider=llm_provider,
            top_k=args.top_k,
        )

        print(response.model_dump_json(indent=2))

    finally:
        db.close()


if __name__ == "__main__":
    main()
