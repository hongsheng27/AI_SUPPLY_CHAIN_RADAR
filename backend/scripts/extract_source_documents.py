"""Extract signals from the corpus, segment by segment, resumably.

    .venv/bin/python -m backend.scripts.extract_source_documents --status
    .venv/bin/python -m backend.scripts.extract_source_documents
    .venv/bin/python -m backend.scripts.extract_source_documents --document 16 --force

Resumable because the run is long and interruptible: a dropped connection has
already killed one attempt partway. A document that already has a successful run
under this segmentation is skipped, so restarting costs nothing and never produces a
second generation of the same document. A document without segments is segmented
first.

A run left at "running" by a killed process can be closed with --close-orphans.
That is not automatic: "running" looks identical whether the process died or is
still working, and closing one automatically already caused two copies of this
script to extract the same documents at once.

Signals are committed per document, so an interruption keeps what finished.
"""

import argparse
import time

from sqlalchemy import func, select

from backend.app.ai.providers.base import ProviderUnavailableError
from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.extraction_run import ExtractionRun
from backend.app.models.source_document import SourceDocument
from backend.app.services.documents.document_segmentation_service import (
    DEFAULT_SEGMENTATION_VERSION,
)
from backend.app.services.signals.extraction_run_service import (
    ExtractionRunFailedError,
    run_source_extraction,
)


def close_orphaned_runs(db, segmentation_version: str) -> int:
    """Mark runs left at "running" as failed. Only when asked.

    Never automatic, because "running" does not distinguish a killed process from a
    live one. Doing it automatically already sabotaged a concurrent run: a second
    copy of this script marked the first copy's in-flight run as failed, then both
    processes extracted the same documents and paid twice.

    Check that nothing is still working before passing --close-orphans:

        ps -eo pid,etime,comm | grep MacOS/Python
    """

    orphans = db.scalars(
        select(ExtractionRun).where(
            ExtractionRun.status == "running",
            ExtractionRun.segmentation_version == segmentation_version,
        )
    ).all()

    for run in orphans:
        run.status = "failed"
        run.error_message = (
            "The process running this extraction was killed before it finished, so "
            "the run can never complete. Re-run the document."
        )

    if orphans:
        db.commit()

    return len(orphans)


def completed_document_ids(db, segmentation_version: str) -> set[int]:
    return {
        document_id
        for (document_id,) in db.execute(
            select(ExtractionRun.source_document_id).where(
                ExtractionRun.segmentation_version == segmentation_version,
                ExtractionRun.status == "success",
            )
        ).all()
    }


def report_status(segmentation_version: str) -> None:
    with SessionLocal() as db:
        documents = db.scalars(select(SourceDocument).order_by(SourceDocument.id)).all()
        done = completed_document_ids(db, segmentation_version)

        print(f"segmentation_version={segmentation_version}")
        print(f"{'doc':<6}{'state':<10}{'segments':>9}{'signals':>9}  title")

        total_signals = 0

        for document in documents:
            run = db.scalar(
                select(ExtractionRun)
                .where(
                    ExtractionRun.source_document_id == document.id,
                    ExtractionRun.segmentation_version == segmentation_version,
                    ExtractionRun.status == "success",
                )
                .order_by(ExtractionRun.id.desc())
            )

            if run is None:
                print(f"d{document.id:<5}{'pending':<10}{'-':>9}{'-':>9}  {document.title[:36]}")
                continue

            signals = db.scalar(
                select(func.count(ExtractedSignal.id)).where(
                    ExtractedSignal.extraction_run_id == run.id
                )
            )
            total_signals += signals
            segments = (run.raw_output or {}).get("segment_count", "?")
            print(
                f"d{document.id:<5}{'done':<10}{segments:>9}{signals:>9}  "
                f"{document.title[:36]}"
            )

        print(f"\n{len(done)}/{len(documents)} documents, {total_signals} signals")


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract the corpus per segment.")
    parser.add_argument("--document", type=int, nargs="*", default=None)
    parser.add_argument("--version", default=DEFAULT_SEGMENTATION_VERSION)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-extract documents that already have a successful run.",
    )
    parser.add_argument("--status", action="store_true")
    parser.add_argument(
        "--close-orphans",
        action="store_true",
        help=(
            "Mark runs stuck at 'running' as failed. Verify no extraction process "
            "is alive first: a live run looks exactly the same."
        ),
    )
    args = parser.parse_args()

    if args.status:
        report_status(args.version)
        return

    with SessionLocal() as db:
        if args.close_orphans:
            orphans = close_orphaned_runs(db, args.version)
            print(f"marked {orphans} run(s) stuck at 'running' as failed")
        else:
            stuck = db.scalar(
                select(func.count(ExtractionRun.id)).where(
                    ExtractionRun.status == "running",
                    ExtractionRun.segmentation_version == args.version,
                )
            )

            if stuck:
                print(
                    f"note: {stuck} run(s) sit at 'running'. Either extraction is "
                    "live elsewhere, or a process was killed. Check before passing "
                    "--close-orphans."
                )

        statement = select(SourceDocument.id).order_by(SourceDocument.id)

        if args.document:
            statement = statement.where(SourceDocument.id.in_(args.document))

        document_ids = list(db.scalars(statement).all())
        done = set() if args.force else completed_document_ids(db, args.version)

    pending = [document_id for document_id in document_ids if document_id not in done]

    print(f"{len(document_ids)} requested, {len(done & set(document_ids))} already done, {len(pending)} to run")

    provider = build_llm_provider()
    started = time.perf_counter()
    signals = 0
    failures: list[tuple[int, str]] = []

    for position, document_id in enumerate(pending, start=1):
        with SessionLocal() as db:
            document = db.get(SourceDocument, document_id)

            try:
                outcome = run_source_extraction(
                    db=db,
                    source=document,
                    provider=provider,
                    segmentation_version=args.version,
                )
            except (ExtractionRunFailedError, ProviderUnavailableError) as error:
                failures.append((document_id, str(error)))
                print(f"[{position}/{len(pending)}] d{document_id}: FAILED {str(error)[:110]}")
                continue

            signals += outcome.persisted_signal_count
            print(
                f"[{position}/{len(pending)}] d{document_id}: "
                f"{(outcome.run.raw_output or {}).get('segment_count')} segments -> "
                f"{outcome.persisted_signal_count} signals "
                f"({signals} so far, {(time.perf_counter() - started) / 60:.1f} min)"
            )

    if failures:
        print(f"\n{len(failures)} documents failed:")
        for document_id, message in failures:
            print(f"  d{document_id}: {message[:160]}")

    print()
    report_status(args.version)


if __name__ == "__main__":
    main()
