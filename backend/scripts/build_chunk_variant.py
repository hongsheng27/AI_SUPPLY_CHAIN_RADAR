"""Build an alternative index of the corpus for retrieval ablation.

    # reuse embeddings already paid for
    .venv/bin/python -m backend.scripts.build_chunk_variant \
        --variant title --from-file outputs/eval/retrieval-index-title.json

    # embed from scratch
    .venv/bin/python -m backend.scripts.build_chunk_variant --variant clean_fixed

Variants
    title        the document title prefixed to each chunk. Chunk boundaries are
                 untouched, so this isolates the effect of the title reaching the
                 vector space at all -- currently it never does, because chunk
                 content is a raw slice of raw_text.
    clean_fixed  the boilerplate disclaimer removed from the chunk that contains
                 it, after chunking. Removing it *before* chunking shifts every
                 later boundary, which confounds the text change with a
                 re-chunking effect; an earlier attempt measured the confound and
                 produced results that pointed in different directions on
                 different splits.

Nothing here touches document_chunks. The baseline stays exactly as measured.
"""

import argparse
import json
from pathlib import Path

from sqlalchemy import delete, select

from backend.app.core.database import SessionLocal
from backend.app.models.document_chunk_variant import DocumentChunkVariant
from backend.app.models.source_document import SourceDocument
from backend.app.rag.chunking import chunk_text
from backend.app.rag.embeddings import build_embedding_provider
from backend.app.services.documents.source_index_service import (
    DEFAULT_CHUNK_OVERLAP,
    DEFAULT_CHUNK_SIZE,
)

# Every 定錨 report opens with the same disclaimer, so the first chunk of every
# document currently shares a long identical prefix.
BOILERPLATE_PREFIX = "警語：定錨產業筆記的經營定位是研調機構"


def strip_boilerplate_from_chunk(chunk: str) -> str:
    """Drop the disclaimer paragraph from a chunk that already exists.

    Applied after chunking, so boundaries are unchanged and the only difference
    from the baseline is the text of one chunk per document.
    """

    kept = [
        paragraph
        for paragraph in chunk.split("\n")
        if not paragraph.strip().startswith(BOILERPLATE_PREFIX)
    ]

    return "\n".join(kept).strip()


def build_rows(variant: str) -> list[dict]:
    rows: list[dict] = []

    with SessionLocal() as db:
        documents = db.scalars(select(SourceDocument).order_by(SourceDocument.id)).all()

        for document in documents:
            raw_text = document.raw_text or ""

            if not raw_text.strip():
                continue

            pieces = chunk_text(
                raw_text,
                chunk_size=DEFAULT_CHUNK_SIZE,
                overlap=DEFAULT_CHUNK_OVERLAP,
            )

            for index, piece in enumerate(pieces):
                if variant == "title":
                    content = f"{document.title}\n\n{piece}"
                elif variant == "clean_fixed":
                    content = strip_boilerplate_from_chunk(piece)
                else:
                    raise ValueError(f"Unknown variant {variant!r}")

                if not content:
                    continue

                rows.append(
                    {
                        "variant_name": variant,
                        "source_document_id": document.id,
                        "chunk_index": index,
                        "content": content,
                    }
                )

    return rows


def rows_from_file(variant: str, path: Path) -> list[dict]:
    """Reuse a cached index so its embeddings are not paid for twice."""

    payload = json.loads(path.read_text(encoding="utf-8"))

    return [
        {
            "variant_name": variant,
            "source_document_id": chunk["source_document_id"],
            "chunk_index": chunk["chunk_index"],
            "content": chunk["content"],
            "embedding": chunk.get("embedding"),
        }
        for chunk in payload["chunks"]
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build or import one chunk variant."
    )
    parser.add_argument("--variant", choices=("title", "clean_fixed"), required=True)
    parser.add_argument(
        "--from-file",
        type=Path,
        default=None,
        help="Import content and embeddings from a cached index instead of "
        "embedding again.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=4,
        help="Chunks per embedding request. The free tier allows 3 requests and "
        "10K tokens per minute, so 4 chunks of ~800 characters fits.",
    )
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()

    with SessionLocal() as db:
        existing = db.scalar(
            select(DocumentChunkVariant).where(
                DocumentChunkVariant.variant_name == args.variant
            )
        )

        if existing is not None and not args.replace:
            raise SystemExit(
                f"Variant {args.variant!r} already exists. Pass --replace to "
                "rebuild it; keeping it avoids paying for the same embeddings "
                "twice."
            )

    if args.from_file is not None:
        rows = rows_from_file(args.variant, args.from_file)
        print(f"imported {len(rows)} chunks from {args.from_file}")
    else:
        rows = build_rows(args.variant)
        provider = build_embedding_provider()
        print(f"variant={args.variant} chunks={len(rows)} embedding...")

        done = 0
        while done < len(rows):
            batch = rows[done : done + args.batch_size]
            vectors = provider.embed_texts(
                [row["content"] for row in batch],
                input_type="document",
            )
            for row, vector in zip(batch, vectors):
                row["embedding"] = vector
            done += len(batch)
            print(f"  {done}/{len(rows)}")

    with SessionLocal() as db:
        db.execute(
            delete(DocumentChunkVariant).where(
                DocumentChunkVariant.variant_name == args.variant
            )
        )
        db.add_all(DocumentChunkVariant(**row) for row in rows)
        db.commit()

        stored = db.scalar(
            select(DocumentChunkVariant).where(
                DocumentChunkVariant.variant_name == args.variant
            )
        )
        print(f"stored variant={args.variant} rows={len(rows)} sample_id={stored.id}")


if __name__ == "__main__":
    main()
