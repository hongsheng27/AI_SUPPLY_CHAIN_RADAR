"""Draw the held-out labelling sample. Deterministic, and the rule is the code.

    .venv/bin/python -m backend.scripts.select_holdout_segments --batch 1   # recorded
    .venv/bin/python -m backend.scripts.select_holdout_segments --batch 2   # drawn

Written as a script rather than done by hand because the selection is the one part
of a held-out measurement that must be defensible without trusting the person who
did it. A sample chosen by eye cannot be distinguished from a sample chosen to
flatter the result, however honestly it was picked.

Batch 1 is recorded as its result, not as a rule, and cannot be re-drawn. It was
run inline before this script existed, stratified by SourceDocument.source_type --
which turned out to be no stratification at all, because 19 of the 20 documents are
"industry_report". The draw collapsed to weight-by-segment-count and the four
largest documents took 12 of 15 places, while advanced packaging, power
architecture, passive components and power devices got none. Those are the
documents whose subject matter maps most directly onto the node vocabulary.

Listing the output verbatim is weaker than a reproducible rule and is the honest
option available: the original code is gone, and a rule reconstructed until it
happened to reproduce these fifteen would be fitted to them.

Batch 2 corrects the allocation and draws only from documents batch 1 missed. It is
a correction, not a second opinion -- batch 1's segments stay in the sample.
Dropping them after seeing the draw was skewed would be a choice made with
knowledge of the sample, which is what this script exists to prevent.
"""

import argparse
import json
import random

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.source_document import SourceDocument

# The five earnings-call and substrate-cycle documents carry the dev/test golden
# cases. Held-out segments must come from documents those labels never touched.
DEV_TEST_DOCUMENTS = (20, 21, 22, 23, 24)

# Shorter than this and a segment is a heading or a one-line chart caption, which
# says nothing about extraction quality either way.
MIN_SEGMENT_LENGTH = 60

# The fifteen batch 1 drew, as (document_id, segment_index). Data, not a rule.
BATCH_1_RESULT = (
    (8, 4), (8, 13), (8, 15), (8, 19),
    (9, 4), (10, 8), (11, 2),
    (16, 3), (16, 21), (16, 40),
    (17, 2), (17, 3), (17, 17), (17, 20),
    (19, 8),
)

BATCHES = {
    2: {
        "seed": 20260814_2,
        "count": 6,
        # Everything batch 1 drew from, plus the dev/test documents. What remains
        # is exactly the set that got zero places.
        "exclude_documents": DEV_TEST_DOCUMENTS + (8, 9, 10, 11, 16, 17, 19),
        # A document too small to have a segment over the length floor would
        # otherwise silently drop out; requiring a minimum makes that explicit.
        "min_document_segments": 6,
    },
}


def eligible_segments(db, batch: dict) -> dict[int, list[DocumentSegment]]:
    documents = {
        document.id: document
        for document in db.scalars(select(SourceDocument)).all()
        if document.id not in batch["exclude_documents"]
    }
    by_document: dict[int, list[DocumentSegment]] = {}

    for segment in db.scalars(
        select(DocumentSegment)
        .where(DocumentSegment.segmentation_version == "v1")
        .order_by(DocumentSegment.source_document_id, DocumentSegment.segment_index)
    ).all():
        document = documents.get(segment.source_document_id)

        if document is None:
            continue

        length = segment.end_offset - segment.start_offset

        if length < MIN_SEGMENT_LENGTH:
            continue

        by_document.setdefault(document.id, []).append(segment)

    floor = batch.get("min_document_segments", 0)
    return {
        document_id: segments
        for document_id, segments in by_document.items()
        if len(segments) >= floor
    }


def draw(db, batch: dict) -> list[DocumentSegment]:
    """Allocate places across documents, then pick within each.

    Round-robin over documents ordered by id rather than proportional to segment
    count. Proportional allocation is what skewed batch 1; giving every eligible
    document a place before any document gets a second one is what stops one long
    document from dominating.
    """

    by_document = eligible_segments(db, batch)
    rng = random.Random(batch["seed"])
    order = sorted(by_document)
    picked: list[DocumentSegment] = []
    round_index = 0

    while len(picked) < batch["count"]:
        progressed = False

        for document_id in order:
            if len(picked) >= batch["count"]:
                break

            candidates = by_document[document_id]

            if round_index >= len(candidates):
                continue

            chosen = rng.choice([s for s in candidates if s not in picked])
            picked.append(chosen)
            progressed = True

        if not progressed:
            raise SystemExit("Not enough eligible segments to fill the batch.")

        round_index += 1

    return sorted(picked, key=lambda s: (s.source_document_id, s.segment_index))


def main() -> None:
    parser = argparse.ArgumentParser(description="Draw held-out segments.")
    parser.add_argument("--batch", type=int, choices=(1, 2), required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.batch == 1:
        if args.json:
            print(json.dumps(
                [{"document_id": d, "segment_index": i} for d, i in BATCH_1_RESULT],
                ensure_ascii=False,
            ))
            return

        print(f"batch 1  recorded result, not reproducible  n={len(BATCH_1_RESULT)}")

        for document_id, segment_index in BATCH_1_RESULT:
            print(f"  d{document_id:<3} 段{segment_index}")

        return

    batch = BATCHES[args.batch]

    with SessionLocal() as db:
        segments = draw(db, batch)
        titles = {
            document.id: document.title
            for document in db.scalars(select(SourceDocument)).all()
        }

    if args.json:
        print(
            json.dumps(
                [
                    {"document_id": s.source_document_id, "segment_index": s.segment_index}
                    for s in segments
                ],
                ensure_ascii=False,
            )
        )
        return

    print(f"batch {args.batch}  seed={batch['seed']}  n={len(segments)}")

    for segment in segments:
        length = segment.end_offset - segment.start_offset
        print(
            f"  d{segment.source_document_id:<3} 段{segment.segment_index:<4}"
            f"{length:>5} 字  {titles[segment.source_document_id][:34]}"
        )


if __name__ == "__main__":
    main()
