"""Run the 30 labelled segments through the configured model and save the output.

    LLM_PROVIDER=deepinfra uv run python -m backend.scripts.extract_labelled_segments \
        --setup flash-off --repeats 3

R4 (docs/learning/week-10-r-stage.md) compares models on the hand-labelled
segments: the 9 golden paragraphs and the 21 held-out segments, 9 of which carry
no signal. Scored afterwards, for free, by

    score_golden_cases --recorded <file>
    score_holdout --recorded <file>

Writes nothing to the database. The product shows each document's newest
successful extraction run, so a run over a few labelled segments stored there
would replace the whole document's signals on screen. One file per repeat goes to
outputs/r4/ instead, holding per segment what an extraction run's raw_output
holds, plus the time and tokens of each call.

The model resamples, so the same prompt gives somewhat different answers each
time; --repeats runs the set several times to show how far a score moves.
"""

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select

from backend.app.ai.prompts.extract_signal import EXTRACT_SIGNAL_PROMPT_TEMPLATE
from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.evaluation import EvaluationCase
from backend.app.models.prompt_version import PromptVersion
from backend.app.models.source_document import SourceDocument
from backend.app.services.documents.document_segmentation_service import (
    DEFAULT_SEGMENTATION_VERSION,
)
from backend.app.services.signals.extraction_run_service import (
    extract_segment,
    read_segment_text,
    segment_input,
)

OUTPUT_DIR = Path("outputs/r4")
GOLDEN_CASE_SET = "week11_real_corpus"

# The 21 held-out segments under segmentation v2, as (document, segment index):
# the worksheet's segments, located in R3 and carried into English in R5 with
# their indexes unchanged. 12 carry labelled cases and 9 carry no signal.
HOLDOUT_SEGMENTS_V2 = (
    (8, 4), (8, 13), (8, 15), (8, 19),
    (9, 4), (10, 8), (11, 2),
    (12, 14), (12, 15), (13, 2), (14, 2), (15, 5),
    (16, 0), (16, 4), (16, 28),
    (17, 2), (17, 3), (17, 17), (17, 20),
    (18, 4), (19, 7),
)  # fmt: skip


def golden_segments(db, version: str) -> list[tuple[int, int]]:
    """The segment each golden paragraph is, found by its text."""

    found: set[tuple[int, int]] = set()
    cases = db.scalars(
        select(EvaluationCase).where(EvaluationCase.case_set == GOLDEN_CASE_SET)
    ).all()

    for case in cases:
        document = db.get(SourceDocument, case.source_document_id)
        matches = [
            segment.segment_index
            for segment in db.scalars(
                select(DocumentSegment).where(
                    DocumentSegment.source_document_id == document.id,
                    DocumentSegment.segmentation_version == version,
                )
            )
            if read_segment_text(document.raw_text, segment).strip()
            == case.input_text.strip()
        ]

        if len(matches) != 1:
            raise SystemExit(
                f"Golden case {case.id} matches {len(matches)} segments; it must "
                "be exactly one."
            )

        found.add((document.id, matches[0]))

    return sorted(found)


def labelled_segments(db, version: str) -> list[tuple[int, int]]:
    if version != "v2":
        raise SystemExit(
            f"The held-out positions are recorded for v2, not {version!r}."
        )

    return sorted(set(golden_segments(db, version)) | set(HOLDOUT_SEGMENTS_V2))


def load_recorded(path: Path) -> list[tuple[int, dict]]:
    """(document id, segment entry) pairs from a file this script wrote.

    Each entry has the shape of one item in an extraction run's raw_output
    "segments", which is what the scorers read.
    """

    recorded = json.loads(path.read_text(encoding="utf-8"))

    return [
        (run["source_document_id"], entry)
        for run in recorded["runs"]
        for entry in run["segments"]
    ]


def prompt_version_label(db) -> str:
    version = db.scalar(
        select(PromptVersion.version).where(
            PromptVersion.task_type == "signal_extraction",
            PromptVersion.prompt_text == EXTRACT_SIGNAL_PROMPT_TEMPLATE,
        )
    )

    if version is None:
        raise SystemExit(
            "The extraction template is not recorded in prompt_versions, so the "
            "output could not say which prompt produced it. Record it: "
            "python -m backend.scripts.register_prompt_version --all"
        )

    return version


def run_once(db, provider, pairs: list[tuple[int, int]], version: str) -> dict:
    runs: dict[int, list[dict]] = {}
    failures: list[dict] = []

    for document_id, segment_index in pairs:
        source = db.get(SourceDocument, document_id)
        segment = db.scalar(
            select(DocumentSegment).where(
                DocumentSegment.source_document_id == document_id,
                DocumentSegment.segmentation_version == version,
                DocumentSegment.segment_index == segment_index,
            )
        )
        started = time.perf_counter()
        outcome = extract_segment(segment_input(source, segment), provider)

        if outcome.error is not None:
            # Counted, then the rest continue.
            failures.append(
                {
                    "source_document_id": document_id,
                    "segment_index": segment_index,
                    "error": str(outcome.error)[:300],
                }
            )
            print(f"  d{document_id}#{segment_index}: FAILED")
            continue

        seconds = time.perf_counter() - started
        runs.setdefault(document_id, []).append(
            {
                "segment_index": segment_index,
                "subject": segment.subject,
                "grounded": [
                    signal.model_dump(mode="json") for signal in outcome.grounded
                ],
                "rejected_count": len(outcome.rejected),
                "seconds": round(seconds, 2),
                # The last call only: a segment retried after a failure reports
                # the attempt that succeeded.
                "usage": provider.last_usage,
            }
        )
        print(
            f"  d{document_id}#{segment_index}: {len(outcome.grounded)} grounded, "
            f"{len(outcome.rejected)} rejected, {seconds:.1f}s"
        )

    return {
        "runs": [
            {"source_document_id": document_id, "segments": entries}
            for document_id, entries in runs.items()
        ],
        "failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--setup", required=True, help="A name for this model setup.")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--version", default=DEFAULT_SEGMENTATION_VERSION)
    args = parser.parse_args()

    provider = build_llm_provider()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with SessionLocal() as db:
        pairs = labelled_segments(db, args.version)
        prompt_version = prompt_version_label(db)
        print(
            f"{args.setup}: {len(pairs)} segments x {args.repeats}, "
            f"{getattr(provider, 'model', '?')}, prompt {prompt_version}"
        )

        for repeat in range(1, args.repeats + 1):
            print(f"repeat {repeat}")
            started = datetime.now(UTC)
            outcome = run_once(db, provider, pairs, args.version)
            record = {
                "setup": args.setup,
                "repeat": repeat,
                "started_at": started.isoformat(),
                "model_provider": provider.__class__.__name__,
                "model_name": getattr(provider, "model", None),
                "thinking_budget": getattr(provider, "thinking_budget", None),
                "prompt_version": prompt_version,
                "segmentation_version": args.version,
                **outcome,
            }
            path = OUTPUT_DIR / (
                f"{args.setup}-r{repeat}-{started.strftime('%Y%m%d-%H%M%SZ')}.json"
            )
            path.write_text(
                json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"  written: {path} ({len(outcome['failures'])} failed)")


if __name__ == "__main__":
    main()
