"""Shared setup for tests whose subject is not segmentation.

Extraction reads document segments now, so a test about batching, or about an API
route, needs segments to exist before it can extract anything. One segment spanning
the whole document keeps those tests measuring what they were written to measure,
rather than turning each of them into a segmentation test.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.document_segment import DocumentSegment
from backend.app.models.source_document import SourceDocument


def add_whole_document_segments(
    db: Session,
    *,
    segmentation_version: str = "v1",
) -> int:
    """Give every source document one segment covering all of its text."""

    documents = db.scalars(select(SourceDocument).order_by(SourceDocument.id)).all()
    added = 0

    for document in documents:
        raw_text = document.raw_text or ""

        if not raw_text:
            continue

        db.add(
            DocumentSegment(
                segmentation_version=segmentation_version,
                source_document_id=document.id,
                segment_index=0,
                # read_segment_text asserts the stored text starts with this.
                anchor=raw_text[:12],
                start_offset=0,
                end_offset=len(raw_text),
                subject=None,
            )
        )
        added += 1

    db.flush()

    return added
