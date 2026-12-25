"""Make every labelled paragraph exactly one segment, and every segment start a line.

    uv run python -m backend.scripts.align_labelled_segments            # report only
    uv run python -m backend.scripts.align_labelled_segments --snap-to-line-starts
    uv run python -m backend.scripts.align_labelled_segments --apply ...

Two properties the R stage depends on, neither of which the model is asked for:

    exact units      The labels are exhaustive for their unit, so a segment holding
                     a labelled paragraph plus more text turns that text's signals
                     into false positives, and one that holds only part of it
                     misses signals the label expects. The 20 golden cases name a
                     line of a document; the held-out worksheet quotes the 21
                     segments it was labelled on, from a segmentation that no
                     longer exists, so those are found by their text.
    line starts      R5 carries the segments to the English translation by line
                     number, which only works for a segment that starts a line.

Without --snap-to-line-starts, a segment starting mid-line is reported and left
alone. With it, the start moves back to the beginning of its line, and a start that
lands on the previous one's line merges the two.

A labelled paragraph that is not exactly one segment is carved out: a boundary goes
at its first character and at the first character after it, and boundaries inside
it are removed. Carved segments keep the subject of the segment they were cut from.

Writes nothing without --apply. With it, each changed document's segments are
replaced in one transaction, and the changes are logged to outputs/r3/ as offsets
and labels only, never text.
"""

import argparse
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete, func, select

from backend.app.core.database import SessionLocal
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.source_document import SourceDocument
from backend.app.services.documents.document_segmentation_service import (
    DEFAULT_SEGMENTATION_VERSION,
)
from backend.scripts.seed_golden_cases import GOLDEN_GROUPS, resolve_paragraph
from backend.scripts.seed_holdout_cases import WORKSHEET, parse_segment_texts

LOG_DIR = Path("outputs/r3")
ANCHOR_LENGTH = 30


@dataclass(frozen=True)
class LabelledUnit:
    label: str
    source_document_id: int
    start: int
    end: int


def is_line_start(raw_text: str, offset: int) -> bool:
    return offset == 0 or raw_text[offset - 1] == "\n"


def line_start_of(raw_text: str, offset: int) -> int:
    return raw_text.rfind("\n", 0, offset) + 1


def snap_to_line_starts(raw_text: str, starts: list[int]) -> list[int]:
    """Move each start back to its line's beginning; starts sharing a line merge."""

    return sorted({line_start_of(raw_text, start) for start in starts})


def next_unit_start(raw_text: str, end: int) -> int:
    """Where the text after a unit begins: past the whitespace that ends it."""

    while end < len(raw_text) and raw_text[end].isspace():
        end += 1

    return end


def carve(
    raw_text: str, starts: list[int], unit_start: int, unit_end: int
) -> list[int]:
    """Starts with [unit_start, unit_end) made into exactly one segment."""

    following = next_unit_start(raw_text, unit_end)
    kept = {start for start in starts if not unit_start < start < following}
    kept.add(unit_start)

    if following < len(raw_text):
        kept.add(following)

    return sorted(kept)


def is_exactly_one_segment(
    raw_text: str,
    starts: list[int],
    unit_start: int,
    unit_end: int,
) -> bool:
    if unit_start not in starts:
        return False

    position = starts.index(unit_start)
    segment_end = starts[position + 1] if position + 1 < len(starts) else len(raw_text)

    return (
        raw_text[unit_start:segment_end].strip()
        == raw_text[unit_start:unit_end].strip()
    )


def anchor_at(raw_text: str, start: int) -> str:
    """The opening characters of a segment, stopping at the end of its line."""

    return raw_text[start : start + ANCHOR_LENGTH].split("\n")[0]


def occurrences(raw_text: str, text: str) -> list[int]:
    found: list[int] = []
    position = raw_text.find(text)

    while position != -1:
        found.append(position)
        position = raw_text.find(text, position + 1)

    return found


def place_in_order(raw_text: str, texts: list[str], labels: list[str]) -> list[int]:
    """Where each text sits, given that they appear in this order in the document.

    A passage can occur more than once: document 16 repeats most of itself. The
    worksheet's segments are ordered by their old index, so each must sit after the
    one before. Placing them as early as possible and as late as possible gives the
    same answer only when the order allows a single placement; otherwise which
    occurrence was labelled is unknown, and that is refused rather than guessed.
    """

    candidates = []

    for text, label in zip(texts, labels, strict=True):
        found = occurrences(raw_text, text)

        if not found:
            raise ValueError(f"{label}: its text is not in the document.")

        candidates.append(found)

    # The order is only evidence for choosing between copies. Where every text
    # occurs once there is nothing to choose, and the old segmentation's order
    # need not hold: document 16's old segments were numbered through its repeat.
    if all(len(found) == 1 for found in candidates):
        return [found[0] for found in candidates]

    earliest: list[int] = []
    for found, label in zip(candidates, labels, strict=True):
        after = earliest[-1] if earliest else -1
        options = [position for position in found if position > after]

        if not options:
            raise ValueError(f"{label}: no occurrence fits the worksheet's order.")

        earliest.append(options[0])

    latest: list[int] = []
    for found in reversed(candidates):
        before = latest[-1] if latest else len(raw_text)
        latest.append(max(position for position in found if position < before))

    latest.reverse()

    if earliest != latest:
        ambiguous = [
            label
            for label, first, last in zip(labels, earliest, latest, strict=True)
            if first != last
        ]
        raise ValueError(
            f"{ambiguous}: these occur more than once and the worksheet's order "
            "does not decide which occurrence was labelled."
        )

    return earliest


def labelled_units(db) -> list[LabelledUnit]:
    units: list[LabelledUnit] = []

    for group in GOLDEN_GROUPS:
        document = db.get(SourceDocument, group.source_document_id)
        paragraph = resolve_paragraph(document, group)
        lines = (document.raw_text or "").split("\n")
        start = sum(len(line) + 1 for line in lines[: group.paragraph_index])
        units.append(
            LabelledUnit(
                label=f"golden d{group.source_document_id}/p{group.paragraph_index}",
                source_document_id=group.source_document_id,
                start=start,
                end=start + len(paragraph.rstrip()),
            )
        )

    by_document: dict[int, list[tuple[int, str, str]]] = {}

    for label, (document_id, old_index, text) in parse_segment_texts(
        WORKSHEET.read_text(encoding="utf-8")
    ).items():
        by_document.setdefault(document_id, []).append(
            (
                old_index,
                f"held-out {label} (d{document_id} 9.x segment {old_index})",
                text.strip(),
            )
        )

    for document_id, entries in by_document.items():
        entries.sort()
        raw_text = db.get(SourceDocument, document_id).raw_text or ""
        starts = place_in_order(
            raw_text,
            [text for _index, _label, text in entries],
            [label for _index, label, _text in entries],
        )

        for (_index, label, text), start in zip(entries, starts, strict=True):
            units.append(
                LabelledUnit(
                    label=label,
                    source_document_id=document_id,
                    start=start,
                    end=start + len(text),
                )
            )

    return units


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", default=DEFAULT_SEGMENTATION_VERSION)
    parser.add_argument("--snap-to-line-starts", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    with SessionLocal() as db:
        units = labelled_units(db)
        segments_by_document: dict[int, list[DocumentSegment]] = {}

        for segment in db.scalars(
            select(DocumentSegment)
            .where(DocumentSegment.segmentation_version == args.version)
            .order_by(DocumentSegment.source_document_id, DocumentSegment.segment_index)
        ).all():
            segments_by_document.setdefault(segment.source_document_id, []).append(
                segment
            )

        missing = sorted(
            {u.source_document_id for u in units} - set(segments_by_document)
        )

        if missing:
            raise SystemExit(
                f"Documents {missing} carry labels but have no {args.version!r} "
                "segments. Segment them first."
            )

        log: dict[str, object] = {
            "segmentation_version": args.version,
            "snap_to_line_starts": args.snap_to_line_starts,
            "documents": {},
        }
        changed_documents: dict[int, list[int]] = {}
        mid_line_total = 0

        for document_id, segments in segments_by_document.items():
            raw_text = db.get(SourceDocument, document_id).raw_text or ""
            original = [segment.start_offset for segment in segments]
            starts = list(original)
            entry: dict[str, object] = {"segments_before": len(original)}

            mid_line = [s for s in starts if not is_line_start(raw_text, s)]
            mid_line_total += len(mid_line)

            if mid_line:
                entry["mid_line_starts"] = mid_line
                print(f"d{document_id}: {len(mid_line)} segment(s) start mid-line")

                if args.snap_to_line_starts:
                    starts = snap_to_line_starts(raw_text, starts)

            carved: list[str] = []

            for unit in (u for u in units if u.source_document_id == document_id):
                if is_exactly_one_segment(raw_text, starts, unit.start, unit.end):
                    continue

                inside = [s for s in starts if unit.start < s < unit.end]
                reason = (
                    f"split across {len(inside) + 1} segments"
                    if inside
                    else "shares its segment with other text"
                )
                starts = carve(raw_text, starts, unit.start, unit.end)
                carved.append(f"{unit.label}: {reason}")
                print(f"d{document_id}: carved {unit.label} -- {reason}")

            if carved:
                entry["carved"] = carved

            if starts != original:
                entry["starts_before"] = original
                entry["starts_after"] = starts
                entry["segments_after"] = len(starts)
                changed_documents[document_id] = starts

            if len(entry) > 1:
                log["documents"][str(document_id)] = entry

        remaining = [
            unit.label
            for unit in units
            if not is_exactly_one_segment(
                db.get(SourceDocument, unit.source_document_id).raw_text or "",
                changed_documents.get(
                    unit.source_document_id,
                    [
                        s.start_offset
                        for s in segments_by_document[unit.source_document_id]
                    ],
                ),
                unit.start,
                unit.end,
            )
        ]

        if remaining:
            raise SystemExit(f"Still not exactly one segment: {remaining}")

        print(
            f"\n{len(units)} labelled paragraphs; {mid_line_total} mid-line start(s); "
            f"{len(changed_documents)} document(s) would change"
        )

        if not args.apply:
            print("report only: nothing written. Pass --apply to write.")
            return

        if not changed_documents:
            print("nothing to write.")
            return

        signals = db.scalar(
            select(func.count(ExtractedSignal.id))
            .join(DocumentSegment, ExtractedSignal.segment_id == DocumentSegment.id)
            .where(
                DocumentSegment.segmentation_version == args.version,
                DocumentSegment.source_document_id.in_(changed_documents),
            )
        )

        if signals:
            raise SystemExit(
                f"{signals} extracted signal(s) point at these segments. Re-cutting "
                "segments that have been extracted would orphan them."
            )

        for document_id, starts in changed_documents.items():
            raw_text = db.get(SourceDocument, document_id).raw_text or ""
            originals = segments_by_document[document_id]
            ends = starts[1:] + [len(raw_text)]
            replacements = []

            for index, (start, end) in enumerate(zip(starts, ends, strict=True)):
                source = max(
                    (s for s in originals if s.start_offset <= start),
                    key=lambda s: s.start_offset,
                    default=originals[0],
                )
                replacements.append(
                    DocumentSegment(
                        segmentation_version=args.version,
                        source_document_id=document_id,
                        segment_index=index,
                        anchor=anchor_at(raw_text, start),
                        start_offset=start,
                        end_offset=end,
                        subject=source.subject,
                        subject_company_id=source.subject_company_id,
                        prompt_version_id=source.prompt_version_id,
                        model_name=source.model_name,
                    )
                )

            db.execute(
                delete(DocumentSegment).where(
                    DocumentSegment.segmentation_version == args.version,
                    DocumentSegment.source_document_id == document_id,
                )
            )
            db.add_all(replacements)

        db.commit()

        LOG_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%SZ")
        path = LOG_DIR / f"segment-alignment-{stamp}.json"
        path.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"written; log at {path}")


if __name__ == "__main__":
    main()
