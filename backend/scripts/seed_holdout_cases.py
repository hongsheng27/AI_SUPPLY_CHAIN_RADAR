"""Turn the held-out worksheet into EvaluationCase rows.

    .venv/bin/python -m backend.scripts.seed_holdout_cases --check
    .venv/bin/python -m backend.scripts.seed_holdout_cases

Parses `outputs/review/holdout-worksheet.md`, which a human filled in by hand. The
worksheet is not committed -- it quotes the corpus verbatim -- so this script is the
record of how its contents became labels.

Only company, supply_chain_node and signal_type are labelled. The four annotation
fields stay NULL and the scorer treats NULL as unlabelled rather than as a wrong
answer; see OPTIONAL_FIELDS in evaluation_service.

Refuses rather than repairs. Every check here failed at least once on the real
worksheet: a node that exists in the database but not in the prompt, a company that
resolves to nothing, and answer lines carrying the placeholder pipes the human typed
around instead of over.
"""

import argparse
import re
from pathlib import Path

from sqlalchemy import delete, select

from backend.app.ai.prompts.extract_signal import ALLOWED_SUPPLY_CHAIN_NODES
from backend.app.core.database import SessionLocal
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.evaluation import EvaluationCase
from backend.app.models.source_document import SourceDocument
from backend.app.schemas.extracted_signal import SignalType
from backend.app.services.documents.document_segmentation_service import (
    DEFAULT_SEGMENTATION_VERSION,
)
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.graph.graph_mapping import find_node_exact

WORKSHEET = Path("outputs/review/holdout-worksheet.md")
CASE_SET = "week11_holdout"
SPLIT = "holdout"

HEADING = re.compile(r"^### (S\d+)\s+d(\d+) 段(\d+)")
NO_SIGNAL = {"無", "none", "無訊號"}


class WorksheetError(SystemExit):
    pass


def parse(text: str) -> tuple[list[dict], list[tuple[str, int, int]]]:
    """Answer rows, and the segments marked as carrying no signal.

    Empty fields are dropped before counting, so a line still holding the
    placeholder pipes -- "Tesla | | null | | capex_increase" -- parses to the three
    values the human meant. Their format is not the measurement; asking them to go
    back and tidy 19 lines would be.
    """

    rows: list[dict] = []
    empty: list[tuple[str, int, int]] = []
    current: tuple[str, int, int] | None = None

    for number, line in enumerate(text.splitlines(), start=1):
        heading = HEADING.match(line)

        if heading:
            current = (
                heading.group(1),
                int(heading.group(2)),
                int(heading.group(3)),
            )
            continue

        if not line.startswith(">") or current is None:
            continue

        body = line[1:].strip()

        if not body:
            continue

        if body in NO_SIGNAL:
            empty.append(current)
            continue

        fields = [part.strip() for part in body.split("|") if part.strip()]

        if len(fields) != 3:
            raise WorksheetError(
                f"{WORKSHEET}:{number}: {len(fields)} field(s), expected "
                f"company | node | signal_type -- {body!r}"
            )

        rows.append(
            {
                "label": current[0],
                "document_id": current[1],
                "segment_index": current[2],
                "company": fields[0],
                "node": fields[1],
                "signal_type": fields[2],
                "line": number,
            }
        )

    return rows, empty


def resolve(db, rows: list[dict]) -> list[dict]:
    """Attach ids, refusing anything the product could not itself produce.

    A label the model is structurally incapable of matching is not a hard case, it
    is a guaranteed failure that reads as a model error. The eighteenth node exists
    in the database and is absent from the prompt, so it never appears in 1,050
    extracted signals; one worksheet row used it.
    """

    allowed = {name.lower(): name for name in ALLOWED_SUPPLY_CHAIN_NODES}
    types = {member.value for member in SignalType}
    resolver = CompanyResolver(db)
    problems: list[str] = []
    resolved: list[dict] = []

    for row in rows:
        node_id = None
        node_name = row["node"]

        if node_name.lower() != "null":
            canonical = allowed.get(node_name.lower())

            if canonical is None:
                problems.append(
                    f"line {row['line']} ({row['label']}): node {node_name!r} is not "
                    "one of the 17 in the prompt, so no extracted signal can carry it"
                )
                continue

            node = find_node_exact(db, canonical)

            if node is None:
                problems.append(
                    f"line {row['line']} ({row['label']}): node {canonical!r} is in "
                    "the prompt but missing from supply_chain_nodes"
                )
                continue

            node_id = node.id
            node_name = canonical

        if row["signal_type"] not in types:
            problems.append(
                f"line {row['line']} ({row['label']}): "
                f"signal_type {row['signal_type']!r} is not in the enum"
            )
            continue

        company_id = None

        if row["company"].lower() != "null":
            company = resolver.resolve(row["company"])

            if company is None:
                problems.append(
                    f"line {row['line']} ({row['label']}): company "
                    f"{row['company']!r} resolves to nothing, so its case would "
                    "match any unresolved company including the wrong one"
                )
                continue

            company_id = company.id

        resolved.append({**row, "company_id": company_id, "node_id": node_id})

    if problems:
        raise WorksheetError(
            "The worksheet has rows this measurement cannot use:\n  "
            + "\n  ".join(problems)
            + "\n\nFix the worksheet or decide to drop those rows. Seeding them "
            "would record a label the model cannot match as a model failure."
        )

    return resolved


def parse_segment_texts(text: str) -> dict[str, tuple[int, int, str]]:
    """Each worksheet segment's quoted text, by label: (document, 9.x index, text).

    The worksheet was drawn from Week 9's segmentation, which was lost with the
    database. Its segment numbers mean nothing to a re-segmentation, but it quotes
    every segment verbatim inside a fenced block, so the text is what locates them.
    """

    texts: dict[str, tuple[int, int, str]] = {}
    current: tuple[str, int, int] | None = None
    block: list[str] | None = None

    for line in text.splitlines():
        heading = HEADING.match(line)

        if heading:
            current = (heading.group(1), int(heading.group(2)), int(heading.group(3)))
            continue

        if not line.startswith("```") or current is None:
            if block is not None:
                block.append(line)
            continue

        if block is None:
            block = []
            continue

        label, document_id, old_index = current
        texts[label] = (document_id, old_index, "\n".join(block))
        current, block = None, None

    return texts


def collapse_identical(rows: list[dict]) -> list[dict]:
    """One case per segment and resolved label, keeping every name it was written as.

    Two worksheet rows can name different companies that resolve to the same one:
    S17 labels both 日月光 and its subsidiary 矽品, and an alias now sends both to
    ASE. Extraction keeps one signal per company, node and type in a segment, so
    the second of two identical cases could never be matched and would count as a
    miss every time.
    """

    kept: dict[tuple, dict] = {}

    for row in rows:
        key = (row["label"], row["company_id"], row["node_id"], row["signal_type"])

        if key in kept:
            kept[key]["written_as"].append(row["company"])
        else:
            kept[key] = {**row, "written_as": [row["company"]]}

    return list(kept.values())


def segment_texts(
    db,
    quoted: dict[str, tuple[int, int, str]],
    version: str = DEFAULT_SEGMENTATION_VERSION,
) -> dict[str, str]:
    """Each label's segment under `version`, verbatim, found by its quoted text.

    Matching ignores only surrounding whitespace. A segment that holds the quoted
    text plus more is not a match: align_labelled_segments has to make it one first.
    """

    raw = {
        document.id: document.raw_text or ""
        for document in db.scalars(select(SourceDocument)).all()
    }
    by_stripped_text: dict[tuple[int, str], str] = {}

    for segment in db.scalars(
        select(DocumentSegment).where(DocumentSegment.segmentation_version == version)
    ).all():
        text = raw[segment.source_document_id][
            segment.start_offset : segment.end_offset
        ]
        by_stripped_text[(segment.source_document_id, text.strip())] = text

    return {
        label: by_stripped_text[(document_id, text.strip())]
        for label, (document_id, _old_index, text) in quoted.items()
        if (document_id, text.strip()) in by_stripped_text
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the held-out cases.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Parse and validate without writing. Exits non-zero on any problem.",
    )
    args = parser.parse_args()

    if not WORKSHEET.exists():
        raise WorksheetError(f"{WORKSHEET} is missing.")

    worksheet = WORKSHEET.read_text(encoding="utf-8")
    rows, empty = parse(worksheet)

    with SessionLocal() as db:
        resolved = collapse_identical(resolve(db, rows))
        texts = segment_texts(db, parse_segment_texts(worksheet))

        for row in resolved:
            if row["label"] not in texts:
                raise WorksheetError(
                    f"{row['label']}: its quoted text is not exactly one segment "
                    f"under segmentation {DEFAULT_SEGMENTATION_VERSION!r}. Run "
                    "align_labelled_segments first."
                )

        print(f"{len(resolved)} case(s) across {len({(r['document_id'], r['segment_index']) for r in resolved})} segment(s)")
        print(f"{len(empty)} segment(s) marked as carrying no signal")

        if args.check:
            print("\n--check: nothing written")
            return

        removed = db.execute(
            delete(EvaluationCase).where(EvaluationCase.case_set == CASE_SET)
        ).rowcount

        if removed:
            print(f"replaced {removed} existing case(s) in {CASE_SET!r}")

        for row in resolved:
            db.add(
                EvaluationCase(
                    case_set=CASE_SET,
                    split=SPLIT,
                    source_document_id=row["document_id"],
                    # The whole segment, verbatim. The scorer finds the segment by
                    # matching this against the corpus, so a trimmed or tidied text
                    # would silently fail to match.
                    input_text=texts[row["label"]],
                    expected_company_id=row["company_id"],
                    expected_node_id=row["node_id"],
                    expected_signal_type=row["signal_type"],
                    notes=(
                        f"{row['label']} (d{row['document_id']} 9.x segment "
                        f"{row['segment_index']}), labelled by hand from the source "
                        f"text: {' / '.join(row['written_as'])} | {row['node']} | "
                        f"{row['signal_type']}"
                        + (
                            "; written as two names that resolve to one company"
                            if len(row["written_as"]) > 1
                            else ""
                        )
                    ),
                )
            )

        db.commit()
        print(f"wrote {len(resolved)} case(s) to {CASE_SET!r} split {SPLIT!r}")


if __name__ == "__main__":
    main()
