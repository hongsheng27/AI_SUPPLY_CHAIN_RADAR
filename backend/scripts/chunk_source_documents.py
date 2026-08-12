import argparse

from sqlalchemy import func, select

from backend.app.core.database import SessionLocal
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.source_document import SourceDocument
from backend.app.rag.chunking import chunk_text


def source_has_chunks(db, source_document_id: int) -> bool:
    chunk_count = db.scalar(
        select(func.count(DocumentChunk.id)).where(
            DocumentChunk.source_document_id == source_document_id
        )
    )

    return chunk_count > 0


def chunk_source_document(
      *,
      db,
      source_document: SourceDocument,
      chunk_size: int,
      overlap: int,
  ) -> int:
      chunks = chunk_text(
          source_document.raw_text,
          chunk_size=chunk_size,
          overlap=overlap,
      )

      for chunk_index, content in enumerate(chunks):
          document_chunk = DocumentChunk(
              source_document_id=source_document.id,
              content=content,
              chunk_index=chunk_index,
              chunk_metadata={
                  "source_type": source_document.source_type,
                  "published_at": source_document.published_at,
              },
          )
          db.add(document_chunk)

      return len(chunks)

def main() -> None:
      parser = argparse.ArgumentParser(
          description="Split SourceDocument.raw_text into DocumentChunk rows."
      )
      parser.add_argument(
          "--chunk-size",
          type=int,
          default=800,
          help="Maximum characters per chunk. Default: 800.",
      )
      parser.add_argument(
          "--overlap",
          type=int,
          default=100,
          help="Characters repeated between adjacent chunks. Default: 100.",
      )
      args = parser.parse_args()

      db = SessionLocal()
      try:
          source_documents = db.execute(
              select(SourceDocument).order_by(SourceDocument.id)
          ).scalars()

          created_total = 0
          skipped_total = 0

          for source_document in source_documents:
              if source_has_chunks(db, source_document.id):
                  print(
                      f"Skipping SourceDocument {source_document.id}: "
                      f"{source_document.title} already has chunks."
                  )
                  skipped_total += 1
                  continue

              created_count = chunk_source_document(
                  db=db,
                  source_document=source_document,
                  chunk_size=args.chunk_size,
                  overlap=args.overlap,
              )
              created_total += created_count

              print(
                  f"Chunked SourceDocument {source_document.id}: "
                  f"{source_document.title} -> {created_count} chunks."
              )

          db.commit()

          print(f"\nCreated chunks: {created_total}")
          print(f"Skipped sources: {skipped_total}")

      finally:
          db.close()


if __name__ == "__main__":
    main()
