"""Segment the corpus into the units extraction will read.

    .venv/bin/python -m backend.scripts.segment_source_documents --status
    .venv/bin/python -m backend.scripts.segment_source_documents --document 21
    .venv/bin/python -m backend.scripts.segment_source_documents

Extraction segments a document that has no segments, so this is only needed to look
at a segmentation before extracting, to redo one, or to open a new version.

One call per document. A document already segmented under this version is skipped
unless --replace is passed: re-segmenting moves ground that golden cases and
reported figures stand on, so it has to be asked for.

A document whose anchors do not resolve is reported and skipped rather than
stopping the run, and it is left with no segments at all rather than a partial set,
because extraction would silently skip whatever fell outside a partial one.
"""

import argparse

from sqlalchemy import func, select

from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.source_document import SourceDocument
from backend.app.services.documents.document_segmentation_service import (
    DEFAULT_SEGMENTATION_VERSION,
    SegmentationError,
    read_segment_text,
    segment_source_document,
)


def report_status(version: str) -> None:
    with SessionLocal() as db:
        documents = db.scalars(select(SourceDocument).order_by(SourceDocument.id)).all()
        print(f"segmentation_version={version}")
        print(f"{'doc':<6}{'chars':>7}{'segments':>10}{'with subject':>14}  title")

        total_segments = 0

        for document in documents:
            segments = db.scalars(
                select(DocumentSegment)
                .where(
                    DocumentSegment.segmentation_version == version,
                    DocumentSegment.source_document_id == document.id,
                )
                .order_by(DocumentSegment.segment_index)
            ).all()
            named = sum(1 for segment in segments if segment.subject)
            total_segments += len(segments)

            # Re-read every segment, so a corpus edit shows up here rather than in
            # a measurement later.
            for segment in segments:
                read_segment_text(document.raw_text or "", segment)

            print(
                f"d{document.id:<5}{len(document.raw_text or ''):>7}"
                f"{len(segments):>10}{named:>14}  {document.title[:38]}"
            )

        resolved = db.scalar(
            select(func.count(DocumentSegment.id)).where(
                DocumentSegment.segmentation_version == version,
                DocumentSegment.subject_company_id.is_not(None),
            )
        )
        print(f"\n{total_segments} segments, {resolved} with a subject resolved to the graph")


def main() -> None:
    parser = argparse.ArgumentParser(description="Segment source documents.")
    parser.add_argument("--document", type=int, nargs="*", default=None)
    parser.add_argument("--version", default=DEFAULT_SEGMENTATION_VERSION)
    parser.add_argument("--replace", action="store_true")
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args()

    if args.status:
        report_status(args.version)
        return

    with SessionLocal() as db:
        statement = select(SourceDocument).order_by(SourceDocument.id)

        if args.document:
            statement = statement.where(SourceDocument.id.in_(args.document))

        document_ids = list(db.scalars(statement.with_only_columns(SourceDocument.id)).all())

    provider = build_llm_provider()
    failures: list[tuple[int, str]] = []

    for position, document_id in enumerate(document_ids, start=1):
        with SessionLocal() as db:
            document = db.get(SourceDocument, document_id)

            try:
                segments = segment_source_document(
                    db=db,
                    source=document,
                    provider=provider,
                    segmentation_version=args.version,
                    replace=args.replace,
                )
            except SegmentationError as error:
                db.rollback()
                message = str(error)

                if "already segmented" in message:
                    print(f"[{position}/{len(document_ids)}] d{document_id}: skipped, already segmented")
                    continue

                failures.append((document_id, message))
                print(f"[{position}/{len(document_ids)}] d{document_id}: FAILED {message}")
                continue

            named = sum(1 for segment in segments if segment.subject)
            print(
                f"[{position}/{len(document_ids)}] d{document_id}: "
                f"{len(segments)} segments, {named} with a subject"
            )

    if failures:
        print(f"\n{len(failures)} documents could not be segmented:")
        for document_id, message in failures:
            print(f"  d{document_id}: {message}")

    report_status(args.version)


if __name__ == "__main__":
    main()
