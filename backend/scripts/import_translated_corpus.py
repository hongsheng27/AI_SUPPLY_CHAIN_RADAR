"""Turn ai_radar_en, a copy of the Chinese database, into the English one.

    DATABASE_URL=<ai_radar_en> uv run python -m backend.scripts.import_translated_corpus
    DATABASE_URL=<ai_radar_en> uv run python -m backend.scripts.import_translated_corpus --apply

R5 (docs/learning/week-10-r-stage.md). The English translation is aligned line by
line with the Chinese, so nothing is asked of a model: each segment keeps its line,
and each labelled case keeps its line or its segment.

- The 26 documents take their English text, title and language. A document whose
  line count or blank lines differ from the Chinese is refused, because carrying a
  segment by line number would then land it on the wrong text. Document 16 is cut
  where its opening repeats, as the Chinese was in R3.
- Segments keep their company and their line; offsets and anchors are recomputed.
- Labelled cases keep their labels; only their passage becomes English.
- Documents 2 and 7 have no English and are removed with what points at them.
- The Chinese extraction results are cleared: they cite text this database no
  longer holds. The Chinese database keeps them. Chunks wait for R8, which
  re-chunks and re-embeds.

Refuses to run against any database but ai_radar_en, writes nothing without
--apply, and checks the result before committing. Prints counts, never text.
"""

import argparse
import os
from pathlib import Path

from sqlalchemy import delete, select

from backend.app.ai.providers.run_guard import database_name
from backend.app.core.database import SessionLocal
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.evaluation import (
    EvaluationCase,
    EvaluationResult,
    EvaluationRun,
)
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.extraction_run import ExtractionRun
from backend.app.models.source_document import SourceDocument
from backend.app.models.thesis import ThesisImpact
from backend.app.models.weekly_report import WeeklyReport
from backend.app.services.documents.document_segmentation_service import (
    DEFAULT_SEGMENTATION_VERSION,
)
from backend.scripts.align_labelled_segments import anchor_at, is_line_start
from backend.scripts.import_corpus_documents import (
    CORPUS_DIR,
    REPEATED_DOCUMENT_ID,
    read_corpus_text,
    repeated_tail_start,
)

TARGET_DATABASE = "ai_radar_en"
LANGUAGE = "en"
REMOVED_DOCUMENT_IDS = (2, 7)
GOLDEN_CASE_SET = "week11_real_corpus"
HOLDOUT_CASE_SET = "week11_holdout"

# The English file for each document, as the translation's manifest pairs them.
ENGLISH_FILES = {
    6: "Ampoc Far-East (2493) - Operating Review",
    8: "Taiwan Stock Market Industry Weekly 2026-7-26",
    9: "Taiwan Stock Market Industry Weekly 2026-8-2",
    10: "2026 Online Industry Seminar-01-Macroeconomics",
    11: "2026 Online Industry Seminar-02-Fab Facilities",
    12: "2026 Online Industry Seminar-03-Advanced Packaging",
    13: "2026 Online Industry Seminar-04-Power Architecture",
    14: "2026 Online Industry Seminar-05-Passive Components",
    15: "2026 Online Industry Seminar-06-Power Semiconductors",
    16: "2026 Online Industry Seminar-07-Optical Communications",
    17: "2026 Online Industry Seminar-08-QA",
    18: "Taiwan Stock Market Industry Weekly 2026-8-9",
    19: "Taiwan Business Cycle Monitoring, Leading and Coincident Indicators 2026-06",
    20: "ASML - Earnings Call Summary",
    21: "Micron (MU) - Earnings Call Summary",
    22: "Intel (INTC) - Earnings Call Summary",
    23: "Broadcom (AVGO) - Earnings Call Summary",
    24: "IC Substrate Industry to Enter a Capacity Expansion Cycle in 2026-2028",
    25: (
        "Computex 2026 Special Report 1 - Agentic AI Drives Servers Toward "
        "Multi-Node Architectures"
    ),
    26: "Computex 2026 Special Report 2 - AMD MI450 Helios Rack",
    27: "Taiwan Stock Market Industry Weekly 2026-6-7",
    28: "Taiwan Stock Market Industry Weekly 2026-6-14",
    29: "Taiwan Stock Market Industry Weekly 2026-6-21",
    30: "Taiwan Stock Market Industry Weekly 2026-6-28",
    31: "Taiwan Stock Market Industry Weekly 2026-7-5",
    32: "Taiwan Stock Market Industry Weekly 2026-7-12",
}


def line_starts(text: str) -> list[int]:
    starts = [0]
    position = text.find("\n")

    while position != -1:
        starts.append(position + 1)
        position = text.find("\n", position + 1)

    return starts


def alignment_problem(chinese: str, english: str) -> str | None:
    """Why the two cannot be carried line by line, or None if they can."""

    chinese_lines = chinese.split("\n")
    english_lines = english.split("\n")

    if len(chinese_lines) != len(english_lines):
        return f"{len(chinese_lines)} Chinese lines but {len(english_lines)} English"

    blank_mismatch = [
        index
        for index, (zh, en) in enumerate(zip(chinese_lines, english_lines, strict=True))
        if (zh.strip() == "") != (en.strip() == "")
    ]

    if blank_mismatch:
        return f"blank lines differ at lines {blank_mismatch[:5]}"

    return None


def carry_starts(chinese: str, english: str, starts: list[int]) -> list[int]:
    """Each Chinese segment start moved to the start of the same English line."""

    english_starts = line_starts(english)
    carried = []

    for start in starts:
        if not is_line_start(chinese, start):
            raise ValueError(f"Segment start {start} is not at a line start.")

        carried.append(english_starts[chinese.count("\n", 0, start)])

    return carried


def english_text(document_id: int, corpus_dir: Path = CORPUS_DIR) -> str:
    text = read_corpus_text(corpus_dir / f"{ENGLISH_FILES[document_id]}.txt")

    if document_id == REPEATED_DOCUMENT_ID:
        cut = repeated_tail_start(text)

        if cut is None:
            raise ValueError(
                f"d{document_id}: the English has no repeated tail to cut."
            )

        text = text[:cut]

    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="Write the changes.")
    args = parser.parse_args()

    target = database_name(os.environ.get("DATABASE_URL"))

    if target != TARGET_DATABASE:
        raise SystemExit(
            f"DATABASE_URL points at {target!r}. This script rewrites a database into "
            f"English and runs only against {TARGET_DATABASE!r}."
        )

    version = DEFAULT_SEGMENTATION_VERSION

    with SessionLocal() as db:
        documents = {
            document.id: document
            for document in db.scalars(select(SourceDocument)).all()
        }
        expected = set(ENGLISH_FILES) | set(REMOVED_DOCUMENT_IDS)

        if set(documents) != expected:
            raise SystemExit(
                f"Expected documents {sorted(expected)}, found {sorted(documents)}. "
                "Has this database already been converted?"
            )

        english = {
            document_id: english_text(document_id) for document_id in ENGLISH_FILES
        }

        problems = {
            document_id: problem
            for document_id in ENGLISH_FILES
            if (
                problem := alignment_problem(
                    documents[document_id].raw_text, english[document_id]
                )
            )
        }

        if problems:
            raise SystemExit(f"Not aligned line by line: {problems}")

        segments: dict[int, list[DocumentSegment]] = {}
        for segment in db.scalars(
            select(DocumentSegment)
            .where(DocumentSegment.segmentation_version == version)
            .order_by(DocumentSegment.source_document_id, DocumentSegment.segment_index)
        ).all():
            segments.setdefault(segment.source_document_id, []).append(segment)

        # Work out every new position from the Chinese before any text changes.
        new_spans: dict[int, list[tuple[int, int]]] = {}
        for document_id, document_segments in segments.items():
            chinese, target_text = documents[document_id].raw_text, english[document_id]
            starts = carry_starts(
                chinese,
                target_text,
                [segment.start_offset for segment in document_segments],
            )
            new_spans[document_id] = list(
                zip(starts, starts[1:] + [len(target_text)], strict=True)
            )

        case_texts: dict[int, str] = {}
        for case in db.scalars(
            select(EvaluationCase).where(
                EvaluationCase.case_set.in_([GOLDEN_CASE_SET, HOLDOUT_CASE_SET])
            )
        ).all():
            chinese = documents[case.source_document_id].raw_text
            target_text = english[case.source_document_id]

            if case.case_set == GOLDEN_CASE_SET:
                lines = chinese.split("\n")

                if lines.count(case.input_text) != 1:
                    raise SystemExit(f"Golden case {case.id}: its line is not unique.")

                case_texts[case.id] = target_text.split("\n")[
                    lines.index(case.input_text)
                ]
                continue

            matches = [
                index
                for index, segment in enumerate(segments[case.source_document_id])
                if chinese[segment.start_offset : segment.end_offset] == case.input_text
            ]

            if len(matches) != 1:
                raise SystemExit(f"Held-out case {case.id}: not exactly one segment.")

            start, end = new_spans[case.source_document_id][matches[0]]
            case_texts[case.id] = target_text[start:end]

        print(f"documents to English: {len(english)}")
        print(f"segments carried: {sum(len(spans) for spans in new_spans.values())}")
        print(f"cases carried: {len(case_texts)}")

        # Clear what cites Chinese text, children before parents.
        cleared = {
            "thesis impacts": db.execute(delete(ThesisImpact)).rowcount,
            "weekly reports": db.execute(delete(WeeklyReport)).rowcount,
            "evaluation results": db.execute(delete(EvaluationResult)).rowcount,
            "evaluation runs": db.execute(delete(EvaluationRun)).rowcount,
            "extracted signals": db.execute(delete(ExtractedSignal)).rowcount,
            "extraction runs": db.execute(delete(ExtractionRun)).rowcount,
            "legacy cases": db.execute(
                delete(EvaluationCase).where(EvaluationCase.case_set == "legacy")
            ).rowcount,
            "chunks of removed documents": db.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.source_document_id.in_(REMOVED_DOCUMENT_IDS)
                )
            ).rowcount,
            "removed documents": db.execute(
                delete(SourceDocument).where(
                    SourceDocument.id.in_(REMOVED_DOCUMENT_IDS)
                )
            ).rowcount,
        }
        for name, count in cleared.items():
            print(f"cleared {name}: {count}")

        for document_id, target_text in english.items():
            document = documents[document_id]
            document.raw_text = target_text
            document.title = ENGLISH_FILES[document_id]
            document.language = LANGUAGE

        for document_id, document_segments in segments.items():
            for segment, (start, end) in zip(
                document_segments, new_spans[document_id], strict=True
            ):
                segment.start_offset = start
                segment.end_offset = end
                segment.anchor = anchor_at(english[document_id], start)

        for case in db.scalars(
            select(EvaluationCase).where(EvaluationCase.id.in_(case_texts))
        ).all():
            case.input_text = case_texts[case.id]

        db.flush()
        check(db, version)

        if not args.apply:
            db.rollback()
            print("\ndry run: nothing written. Pass --apply to write.")
            return

        db.commit()
        print("\nwritten.")


def check(db, version: str) -> None:
    """The converted database, or a refusal before anything is committed."""

    documents = {d.id: d.raw_text for d in db.scalars(select(SourceDocument)).all()}
    problems: list[str] = []
    by_document: dict[int, list[DocumentSegment]] = {}

    for segment in db.scalars(
        select(DocumentSegment)
        .where(DocumentSegment.segmentation_version == version)
        .order_by(DocumentSegment.source_document_id, DocumentSegment.segment_index)
    ).all():
        by_document.setdefault(segment.source_document_id, []).append(segment)

    for document_id, document_segments in by_document.items():
        text = documents[document_id]
        spans = [(s.start_offset, s.end_offset) for s in document_segments]

        if spans[0][0] != 0 or spans[-1][1] != len(text):
            problems.append(f"d{document_id} is not covered end to end")

        for segment in document_segments:
            if not segment.anchor or not text[segment.start_offset :].startswith(
                segment.anchor
            ):
                problems.append(
                    f"d{document_id} segment {segment.segment_index} anchor"
                )

    for case in db.scalars(select(EvaluationCase)).all():
        text = documents[case.source_document_id]
        segment_texts = [
            text[s.start_offset : s.end_offset]
            for s in by_document[case.source_document_id]
        ]

        if case.case_set == HOLDOUT_CASE_SET and case.input_text not in segment_texts:
            problems.append(f"held-out case {case.id} is not a segment")

        if case.case_set == GOLDEN_CASE_SET and case.input_text.strip() not in [
            t.strip() for t in segment_texts
        ]:
            problems.append(f"golden case {case.id} is not exactly one segment")

    if problems:
        raise SystemExit(f"Check failed: {problems}")

    print(
        f"check passed: {len(by_document)} documents, "
        f"{sum(len(v) for v in by_document.values())} segments"
    )


if __name__ == "__main__":
    main()
