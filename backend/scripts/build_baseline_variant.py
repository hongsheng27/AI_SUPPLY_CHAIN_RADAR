"""Rebuild the `baseline_pre_title` variant from the current chunks (R8).

    .venv/bin/python -m backend.scripts.build_baseline_variant --dry-run
    .venv/bin/python -m backend.scripts.build_baseline_variant

The 9.7 result compared two configurations: dense retrieval over chunks embedded
from their content alone, and the shipped index, whose chunks carry the document
title and are searched by dense and lexical retrieval fused. When the corpus
became English the chunks were rebuilt, so the old baseline no longer exists.

This copies every row of document_chunks into the variant table with the same
document, index and content, and embeds the content without the title. The
boundaries are therefore identical to the shipped index and the only difference
is the title, which is what made the original comparison attributable.

`build_chunk_variant.py` is not reused because it re-chunks raw_text at the
product's default size, which would change the boundaries as well.

The free Voyage tier allows 3 requests and 10K tokens per minute; five English
chunks of about 2,000 characters fit inside one minute's allowance.
"""

import argparse

from sqlalchemy import delete, select

from backend.app.core.database import SessionLocal
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.document_chunk_variant import DocumentChunkVariant
from backend.app.rag.embeddings import build_embedding_provider

VARIANT = "baseline_pre_title"
DEFAULT_BATCH_SIZE = 5


def rows_from_chunks(chunks) -> list[dict]:
    """One variant row per chunk: same document, index and content, no title."""

    return [
        {
            "variant_name": VARIANT,
            "source_document_id": chunk.source_document_id,
            "chunk_index": chunk.chunk_index,
            "content": chunk.content,
        }
        for chunk in chunks
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Rebuild the variant if it already exists.",
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        chunks = db.scalars(
            select(DocumentChunk).order_by(
                DocumentChunk.source_document_id, DocumentChunk.chunk_index
            )
        ).all()
        existing = db.scalar(
            select(DocumentChunkVariant).where(
                DocumentChunkVariant.variant_name == VARIANT
            )
        )
        rows = rows_from_chunks(chunks)

    print(f"chunks: {len(rows)}; variant exists: {existing is not None}")

    if args.dry_run:
        return

    if existing is not None and not args.replace:
        raise SystemExit(
            f"Variant {VARIANT!r} already exists. Pass --replace to rebuild it; "
            "keeping it avoids paying for the same embeddings twice."
        )

    provider = build_embedding_provider()
    for start in range(0, len(rows), args.batch_size):
        batch = rows[start : start + args.batch_size]
        vectors = provider.embed_texts(
            [row["content"] for row in batch],
            input_type="document",
        )
        for row, vector in zip(batch, vectors, strict=True):
            row["embedding"] = vector
        print(f"  {start + len(batch)}/{len(rows)}", flush=True)

    with SessionLocal() as db:
        db.execute(
            delete(DocumentChunkVariant).where(
                DocumentChunkVariant.variant_name == VARIANT
            )
        )
        db.add_all(DocumentChunkVariant(**row) for row in rows)
        db.commit()

    print(f"stored variant={VARIANT} rows={len(rows)}")


if __name__ == "__main__":
    main()
