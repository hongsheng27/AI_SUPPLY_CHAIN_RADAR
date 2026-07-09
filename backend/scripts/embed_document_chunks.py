import argparse
import time

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.document_chunk import DocumentChunk

from backend.app.rag.embeddings import (
    EmbeddingProvider,
    MockEmbeddingProvider,
    VoyageEmbeddingProvider,
)

def build_embedding_provider(provider_name: str) -> EmbeddingProvider:
    if provider_name == "mock":
        return MockEmbeddingProvider()

    if provider_name == "voyage":
        return VoyageEmbeddingProvider()

    raise ValueError(f"Unsupported embedding provider: {provider_name}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate embeddings for DocumentChunk rows."
    )
    parser.add_argument(
        "--provider",
        choices=["mock", "voyage"],
        default="mock",
        help="Embedding provider to use. Default: mock.",
    )
    parser.add_argument(
        "--dimensions",
        type=int,
        default=8,
        help="Mock embedding vector dimensions. Default: 8.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Recompute embeddings even when a chunk already has one.",
    )
    args = parser.parse_args()

    if args.provider == "mock":
        provider = MockEmbeddingProvider(dimensions=args.dimensions)
    else:
        provider = build_embedding_provider(args.provider)

    db = SessionLocal()
    try:
        query = select(DocumentChunk).order_by(DocumentChunk.id)

        if not args.force:
            query = query.where(DocumentChunk.embedding.is_(None))

        chunks = db.execute(query).scalars().all()

        for chunk in chunks:
            # time.sleep(25)
            chunk.embedding = provider.embed_text(chunk.content, input_type="document")
            print(
                f"Embedded DocumentChunk {chunk.id} "
                f"(source_document_id={chunk.source_document_id}, "
                f"chunk_index={chunk.chunk_index})"
            )
            # db.commit()

        db.commit()

        print(f"\nEmbedded chunks: {len(chunks)}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
