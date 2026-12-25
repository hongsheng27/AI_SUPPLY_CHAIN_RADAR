"""Shared setup for tests whose subject is not segmentation.

Extraction reads document segments now, so a test about batching, or about an API
route, needs segments to exist before it can extract anything. One segment spanning
the whole document keeps those tests measuring what they were written to measure,
rather than turning each of them into a segmentation test.

The same goes for the extraction template: extraction refuses to run under one that
prompt_versions does not hold, so those tests register it first.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.ai.prompts.extract_signal import EXTRACT_SIGNAL_PROMPT_TEMPLATE
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.prompt_version import PromptVersion
from backend.app.models.source_document import SourceDocument
from backend.app.services.documents.document_segmentation_service import (
    DEFAULT_SEGMENTATION_VERSION,
)


def register_extraction_template(db: Session) -> PromptVersion:
    """Record the template the code renders, as register_prompt_version would."""

    prompt_version = PromptVersion(
        name="extract_signals",
        version="test",
        task_type="signal_extraction",
        prompt_text=EXTRACT_SIGNAL_PROMPT_TEMPLATE,
    )
    db.add(prompt_version)
    db.flush()

    return prompt_version


def add_whole_document_segments(
    db: Session,
    *,
    segmentation_version: str = DEFAULT_SEGMENTATION_VERSION,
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
