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
from backend.app.services.entity_resolution import CompanyResolver
from backend.app.services.graph_mapping import find_node_exact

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


def segment_texts(db, version: str = "v1") -> dict[tuple[int, int], str]:
    raw = {
        document.id: document.raw_text or ""
        for document in db.scalars(select(SourceDocument)).all()
    }
    return {
        (segment.source_document_id, segment.segment_index): raw[
            segment.source_document_id
        ][segment.start_offset : segment.end_offset]
        for segment in db.scalars(
            select(DocumentSegment).where(
                DocumentSegment.segmentation_version == version
            )
        ).all()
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

    rows, empty = parse(WORKSHEET.read_text(encoding="utf-8"))

    with SessionLocal() as db:
        resolved = resolve(db, rows)
        texts = segment_texts(db)

        for row in resolved:
            key = row["document_id"], row["segment_index"]

            if key not in texts:
                raise WorksheetError(
                    f"{row['label']}: d{key[0]} segment {key[1]} does not exist "
                    "under segmentation v1"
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
                    input_text=texts[(row["document_id"], row["segment_index"])],
                    expected_company_id=row["company_id"],
                    expected_node_id=row["node_id"],
                    expected_signal_type=row["signal_type"],
                    notes=(
                        f"{row['label']} (d{row['document_id']} segment "
                        f"{row['segment_index']}), labelled by hand from the source "
                        f"text: {row['company']} | {row['node']} | "
                        f"{row['signal_type']}"
                    ),
                )
            )

        db.commit()
        print(f"wrote {len(resolved)} case(s) to {CASE_SET!r} split {SPLIT!r}")


if __name__ == "__main__":
    main()
