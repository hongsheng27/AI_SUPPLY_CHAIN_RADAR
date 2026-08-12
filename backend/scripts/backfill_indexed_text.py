"""Give every existing chunk its indexed text and re-embed it.

    .venv/bin/python -m backend.scripts.backfill_indexed_text --dry-run
    .venv/bin/python -m backend.scripts.backfill_indexed_text

Chunks written before `indexed_text` existed were embedded from their content, so
the document title is absent from the vector. This rewrites them to the shipped
configuration: indexed_text carries the title, and the embedding is built from
it.

Runs a document at a time and commits after each, for two reasons. Retrieval
keeps working throughout -- at any moment some documents are on the new index and
some on the old, rather than a portion of the corpus having no vector at all. And
`indexed_text IS NULL` is its own resume marker, so an interrupted run can be
repeated without a checkpoint file and without paying twice for the documents
already done.

Cost: the free Voyage tier allows 3 requests and 10K tokens per minute, so a
156-chunk corpus at four chunks per request takes roughly a quarter of an hour.
"""

import argparse
import time

from sqlalchemy import func, select

from backend.app.core.database import SessionLocal
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.source_document import SourceDocument
from backend.app.rag.chunking import build_indexed_text
from backend.app.rag.embeddings import build_embedding_provider

# Four chunks of about 800 characters fits inside the free tier's per-minute
# token allowance.
DEFAULT_BATCH_SIZE = 4


def pending_document_ids(db) -> list[int]:
    return list(
        db.scalars(
            select(DocumentChunk.source_document_id)
            .where(DocumentChunk.indexed_text.is_(None))
            .group_by(DocumentChunk.source_document_id)
            .order_by(DocumentChunk.source_document_id)
        ).all()
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Backfill indexed_text and re-embed from it."
    )
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would change and embed nothing.",
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        total = db.scalar(select(func.count(DocumentChunk.id))) or 0
        pending = pending_document_ids(db)
        remaining = (
            db.scalar(
                select(func.count(DocumentChunk.id)).where(
                    DocumentChunk.indexed_text.is_(None)
                )
            )
            or 0
        )

    print(f"chunks: {total} total, {remaining} without indexed_text")
    print(f"documents to process: {len(pending)}")

    if args.dry_run:
        with SessionLocal() as db:
            for document_id in pending[:2]:
                document = db.get(SourceDocument, document_id)
                chunk = db.scalars(
                    select(DocumentChunk)
                    .where(DocumentChunk.source_document_id == document_id)
                    .order_by(DocumentChunk.chunk_index)
                    .limit(1)
                ).one()
                preview = build_indexed_text(document.title, chunk.content)
                print(f"\nd{document_id} chunk 0 would become:")
                print(f"  {preview[:110]!r}...")
        return

    if not pending:
        print("nothing to do")
        return

    provider = build_embedding_provider()
    started = time.perf_counter()
    done_chunks = 0

    for position, document_id in enumerate(pending, start=1):
        with SessionLocal() as db:
            document = db.get(SourceDocument, document_id)
            chunks = list(
                db.scalars(
                    select(DocumentChunk)
                    .where(DocumentChunk.source_document_id == document_id)
                    .order_by(DocumentChunk.chunk_index)
                ).all()
            )

            texts = [build_indexed_text(document.title, chunk.content) for chunk in chunks]

            vectors: list[list[float]] = []
            for start in range(0, len(texts), args.batch_size):
                vectors.extend(
                    provider.embed_texts(
                        texts[start : start + args.batch_size],
                        input_type="document",
                    )
                )

            # Text and vector are written together, so a row with indexed_text set
            # always has an embedding built from it.
            for chunk, text, vector in zip(chunks, texts, vectors):
                chunk.indexed_text = text
                chunk.embedding = vector

            db.commit()

        done_chunks += len(chunks)
        elapsed = time.perf_counter() - started
        print(
            f"[{position}/{len(pending)}] d{document_id}: {len(chunks)} chunks "
            f"({done_chunks} done, {elapsed / 60:.1f} min elapsed)"
        )

    with SessionLocal() as db:
        left = (
            db.scalar(
                select(func.count(DocumentChunk.id)).where(
                    DocumentChunk.indexed_text.is_(None)
                )
            )
            or 0
        )

    print(f"\nre-embedded {done_chunks} chunks; {left} still without indexed_text")


if __name__ == "__main__":
    main()
