"""Score the held-out set from extraction already stored. Costs nothing.

    .venv/bin/python -m backend.scripts.score_holdout
    .venv/bin/python -m backend.scripts.score_holdout --disagreements

Separate from score_golden_cases because it iterates segments, not cases. Segments
labelled as carrying no signal have no case, so a case-driven loop builds no group
for them and never counts what the model produced there -- and those segments are
the only place the false-positive rate can be read, since the dev/test set is drawn
entirely from segments that do carry signals.

The held-out labels cover company, supply_chain_node and signal_type only; the four
annotation fields are NULL and score as unlabelled. So exact_match_rate here is over
three fields and seven on dev/test, and the two do not compare.

The ordering is what makes the number mean something: every segment was extracted
before any of them was labelled, and the selection rule was written down before the
draw (backend/scripts/select_holdout_segments.py).
"""

import argparse
import json
from pathlib import Path

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.evaluation import EvaluationCase
from backend.app.models.extraction_run import ExtractionRun
from backend.app.models.source_document import SourceDocument
from backend.app.schemas.extracted_signal import ExtractedSignalCreate
from backend.app.services.documents.document_segmentation_service import (
    DEFAULT_SEGMENTATION_VERSION,
)
from backend.app.services.evaluation.evaluation_service import (
    EVALUATED_FIELDS,
    GroupEvaluation,
    MappedActualSignal,
    calculate_evaluation_metrics,
    evaluate_case_group,
)
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.graph.graph_mapping import find_node_exact
from backend.app.services.signals.extraction_run_service import (
    current_extraction_run_ids,
)
from backend.scripts.extract_labelled_segments import (
    HOLDOUT_SEGMENTS_V2,
    load_recorded,
)
from backend.scripts.select_holdout_segments import BATCH_1_RESULT, BATCHES, draw

CASE_SET = "week11_holdout"


def holdout_segments(db, version: str) -> list[tuple[int, int]]:
    """All twenty-one, labelled or not, in a stable order.

    Under v1 they are redrawn by the 9.x selection rule, so the earlier figures can
    still be reproduced. Under v2 the segmentation changed and the rule would draw
    different segments, so the positions are the ones R3 located.
    """

    if version != "v1":
        return sorted(HOLDOUT_SEGMENTS_V2)

    batch_2 = [
        (segment.source_document_id, segment.segment_index)
        for segment in draw(db, BATCHES[2])
    ]
    return sorted(set(BATCH_1_RESULT) | set(batch_2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the held-out set.")
    parser.add_argument(
        "--disagreements",
        action="store_true",
        help="Print every case the model did not match, and every unmatched signal.",
    )
    parser.add_argument(
        "--runs",
        type=int,
        nargs="+",
        default=None,
        help=(
            "Score these extraction runs instead of the current generation. Needed "
            "to reproduce a figure after the corpus is re-extracted: the held-out "
            "0.6667 belongs to prompt v1.2, whose runs stopped being current the "
            "moment v1.8 replaced them."
        ),
    )
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--version", default=DEFAULT_SEGMENTATION_VERSION)
    parser.add_argument(
        "--recorded",
        type=Path,
        default=None,
        help=(
            "Score a file written by extract_labelled_segments instead of runs in "
            "the database."
        ),
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        cases = list(
            db.scalars(
                select(EvaluationCase)
                .where(EvaluationCase.case_set == CASE_SET)
                .order_by(EvaluationCase.id)
            ).all()
        )

        if not cases:
            raise SystemExit(f"No cases in {CASE_SET!r}. Run seed_holdout_cases first.")

        raw_text = {
            document.id: document.raw_text or ""
            for document in db.scalars(select(SourceDocument)).all()
        }
        segments = {
            (segment.source_document_id, segment.segment_index): segment
            for segment in db.scalars(
                select(DocumentSegment).where(
                    DocumentSegment.segmentation_version == args.version
                )
            ).all()
        }
        wanted = args.runs or list(db.scalars(current_extraction_run_ids()).all())
        runs = db.scalars(
            select(ExtractionRun).where(ExtractionRun.id.in_(wanted))
        ).all()

        stored: dict[tuple[int, int], list[dict]] = {}
        rejected: dict[tuple[int, int], int] = {}

        entries = (
            load_recorded(args.recorded)
            if args.recorded
            else [
                (run.source_document_id, entry)
                for run in runs
                for entry in (run.raw_output or {}).get("segments", [])
            ]
        )

        for document_id, entry in entries:
            key = document_id, entry["segment_index"]
            stored[key] = entry["grounded"]
            rejected[key] = entry.get("rejected_count", 0)

        # Cases carry input_text, not a segment index. Match on the text, which is
        # the whole segment verbatim -- the seeding script copies it from the corpus
        # for exactly this lookup.
        cases_by_key: dict[tuple[int, int], list[EvaluationCase]] = {}

        for case in cases:
            match = next(
                (
                    key
                    for key, segment in segments.items()
                    if key[0] == case.source_document_id
                    and case.input_text
                    == raw_text[segment.source_document_id][
                        segment.start_offset : segment.end_offset
                    ]
                ),
                None,
            )

            if match is None:
                raise SystemExit(
                    f"Case {case.id} does not match any segment in document "
                    f"{case.source_document_id}. The corpus or the segmentation "
                    "moved since seeding."
                )

            cases_by_key.setdefault(match, []).append(case)

        resolver = CompanyResolver(db)
        groups: list[GroupEvaluation] = []
        empty_segment_false_positives = 0
        empty_segment_count = 0
        detail: list[str] = []

        duplicate_count = 0

        for key in holdout_segments(db, args.version):
            actual = []
            # Collapse repeats of the same (company, node, signal_type) inside one
            # segment, which is what the product does before anything reaches a page.
            # Without this a duplicate counts as its own false positive, so the score
            # describes output the product never emits. Not a rare correction; how
            # often: docs/learning/week-09-7-findings.md, Unit 9c.
            seen: set[tuple[str | None, str | None, str]] = set()

            for entry in stored.get(key, []):
                signal = ExtractedSignalCreate(**entry)
                identity = (
                    signal.company,
                    signal.supply_chain_node,
                    signal.signal_type.value,
                )

                if identity in seen:
                    duplicate_count += 1
                    continue

                seen.add(identity)
                company = resolver.resolve(signal.company)
                node = find_node_exact(db, signal.supply_chain_node)
                actual.append(
                    MappedActualSignal(
                        signal=signal,
                        company_id=company.id if company else None,
                        node_id=node.id if node else None,
                    )
                )

            group_cases = cases_by_key.get(key, [])
            evaluations, used = evaluate_case_group(group_cases, actual)
            groups.append(
                GroupEvaluation(
                    case_evaluations=evaluations,
                    actual_signals=actual,
                    used_indexes=used,
                    rejected_signal_count=rejected.get(key, 0),
                )
            )

            if not group_cases:
                empty_segment_count += 1
                empty_segment_false_positives += len(actual)

            if not args.disagreements:
                continue

            for evaluation in evaluations:
                if evaluation.actual_index is not None and all(
                    value
                    for value in (evaluation.field_matches or {}).values()
                    if value is not None
                ):
                    continue

                detail.append(
                    f"  d{key[0]} 段{key[1]}  MISS/PARTIAL  {evaluation.case.notes}"
                )

            for index, mapped in enumerate(actual):
                if index in used:
                    continue

                detail.append(
                    f"  d{key[0]} 段{key[1]}  UNMATCHED     "
                    f"{mapped.signal.company} | {mapped.signal.supply_chain_node} | "
                    f"{mapped.signal.signal_type.value}"
                )

    metrics = calculate_evaluation_metrics(groups)
    metrics["within_segment_duplicates"] = duplicate_count
    metrics["empty_segment_count"] = empty_segment_count
    metrics["empty_segment_false_positives"] = empty_segment_false_positives

    print(f"held-out  segments={len(groups)}  cases={metrics['total_cases']}")
    print(f"  exact_match_rate      {metrics['exact_match_rate']:.4f}   (3 labelled fields)")
    print(f"  triple_match_rate     {metrics['triple_match_rate']:.4f}   (company+node+signal_type)")
    print(f"  citation_coverage     {metrics['citation_coverage']:.4f}   (company+node only)")
    print(f"  passed / partial / failed  "
          f"{metrics['passed_cases']} / {metrics['partial_cases']} / {metrics['failed_cases']}")
    print(f"  false_positive_count  {metrics['false_positive_count']}")
    print(f"  produced_signal_count {metrics['produced_signal_count']}"
          f"   (after collapsing {duplicate_count} within-segment duplicate(s))")
    print(f"  grounding_pass_rate   {metrics['grounding_pass_rate']:.4f}"
          f"  (rejected {metrics['rejected_signal_count']})")
    print()
    print(f"  segments labelled as carrying no signal   {empty_segment_count}")
    print(f"    signals the model produced there        {empty_segment_false_positives}")
    print()
    print("  per-field accuracy (denominated on cases that labelled the field):")

    for field in EVALUATED_FIELDS:
        labelled = metrics[f"{field}_labelled_count"]
        note = "" if labelled == metrics["total_cases"] else f"   ({labelled} labelled)"
        print(f"    {field:22}{metrics[f'{field}_accuracy']:.4f}{note}")

    if detail:
        print("\ndisagreements:")
        for line in detail:
            print(line)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"\nwritten: {args.out}")


if __name__ == "__main__":
    main()
