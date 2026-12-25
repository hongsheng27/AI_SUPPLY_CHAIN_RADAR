"""Score the golden cases against extraction already in the database.

    .venv/bin/python -m backend.scripts.score_golden_cases
    .venv/bin/python -m backend.scripts.score_golden_cases --split test

Costs nothing. The golden cases are exactly segments -- checked at seed time -- and
every segment has been extracted, so the model's answer for each case is already
stored. Replaying stored output rather than calling again is also the only way to
test the harness itself: the same input must produce the same score, and that
cannot be shown while the input is a fresh sample from a nondeterministic model.

Read from the run's per-segment record, not from extracted_signals. The product
deduplicates across the whole document, keeping one signal per company, node and
signal type, which is right for a page nobody wants to see the same thing on five
times. But the labels are per segment: document 22 segment 9 was labelled with
three Intel signals, the model produced all three, and every one lost the
deduplication to an identical key from another segment. Scored against the stored
table that segment reads as extracting nothing at all.

Reports both metrics that exact match cannot separate:

    exact_match       all seven fields right
    citation_coverage matched an extracted signal at all

A field accuracy far below coverage means the label disagrees. A coverage far below
1.0 means the signal was never found. Reading exact match alone, those look the
same.
"""

import argparse
import json
from pathlib import Path

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.evaluation import EvaluationCase
from backend.app.models.extraction_run import ExtractionRun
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
    group_evaluation_cases,
)
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.graph.graph_mapping import find_node_exact
from backend.app.services.signals.extraction_run_service import (
    current_extraction_run_ids,
)
from backend.scripts.extract_labelled_segments import load_recorded

CASE_SET = "week11_real_corpus"


def main() -> None:
    parser = argparse.ArgumentParser(description="Score golden cases from stored output.")
    parser.add_argument("--split", choices=("dev", "test", "all"), default="all")
    parser.add_argument(
        "--runs",
        type=int,
        nargs="+",
        default=None,
        help=(
            "Score these extraction runs instead of the current generation. Needed "
            "to score repeats: the model resamples, so three passes over the same "
            "prompt produce three runs per document and only the last is current."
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
        statement = select(EvaluationCase).where(EvaluationCase.case_set == CASE_SET)

        if args.split != "all":
            statement = statement.where(EvaluationCase.split == args.split)

        cases = list(db.scalars(statement.order_by(EvaluationCase.id)).all())

        if not cases:
            raise SystemExit(f"No cases in split {args.split!r}.")

        segments = {
            (segment.source_document_id, segment.id): segment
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

        # Keyed on (document, segment_index) because the record stores the index,
        # which is stable, rather than the segment row id.
        by_segment: dict[tuple[int, int], list[dict]] = {}
        # How many signals the grounding check threw out for this segment, recorded
        # during extraction. Read rather than assumed zero: the rejection is the
        # auto-reject the product claims, and a replay that reports a pass rate of
        # 1.0 because it never looked is worse than reporting nothing.
        rejected_by_segment: dict[tuple[int, int], int] = {}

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
            key = (document_id, entry["segment_index"])
            by_segment[key] = entry["grounded"]
            rejected_by_segment[key] = entry.get("rejected_count", 0)

        groups: list[GroupEvaluation] = []

        for (document_id, input_text), group_cases in group_evaluation_cases(
            cases
        ).items():
            segment = next(
                (
                    candidate
                    for (candidate_document, _), candidate in segments.items()
                    if candidate_document == document_id
                    and candidate.end_offset - candidate.start_offset
                    >= len(input_text)
                    and candidate.anchor
                    and input_text.startswith(candidate.anchor)
                ),
                None,
            )

            if segment is None:
                raise SystemExit(
                    f"No segment matches the case text in document {document_id}. "
                    "Seeding checks this, so the corpus or the segmentation moved "
                    "since the cases were seeded."
                )

            recorded = by_segment.get((document_id, segment.segment_index), [])
            resolver = CompanyResolver(db)
            actual = []

            for entry in recorded:
                signal = ExtractedSignalCreate(**entry)
                company = resolver.resolve(signal.company)
                node = find_node_exact(db, signal.supply_chain_node)
                actual.append(
                    MappedActualSignal(
                        signal=signal,
                        company_id=company.id if company else None,
                        node_id=node.id if node else None,
                    )
                )
            evaluations, used = evaluate_case_group(group_cases, actual)
            groups.append(
                GroupEvaluation(
                    case_evaluations=evaluations,
                    actual_signals=actual,
                    used_indexes=used,
                    rejected_signal_count=rejected_by_segment.get(
                        (document_id, segment.segment_index), 0
                    ),
                )
            )

    metrics = calculate_evaluation_metrics(groups)

    print(f"split={args.split}  cases={metrics['total_cases']}")
    print(f"  exact_match_rate      {metrics['exact_match_rate']:.4f}")
    print(f"  triple_match_rate     {metrics['triple_match_rate']:.4f}   (company+node+signal_type)")
    print(f"  citation_coverage     {metrics['citation_coverage']:.4f}   (company+node only)")
    print(f"  passed / partial / failed  "
          f"{metrics['passed_cases']} / {metrics['partial_cases']} / {metrics['failed_cases']}")
    print(f"  false_positive_count  {metrics['false_positive_count']}")
    print(f"  produced_signal_count {metrics['produced_signal_count']}")
    print(f"  grounding_pass_rate   {metrics['grounding_pass_rate']:.4f}"
          f"  (rejected {metrics['rejected_signal_count']})")
    print("\n  per-field accuracy (denominated on every case, so bounded by coverage):")

    for field in EVALUATED_FIELDS:
        print(f"    {field:22}{metrics[f'{field}_accuracy']:.4f}")

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"\nwritten: {args.out}")


if __name__ == "__main__":
    main()
