"""Which generation of signals the product shows.

Every read path filters on this. Without it the product displayed every run of
every document at once, so re-extracting a document added a parallel set of
signals instead of replacing them -- and one document was already showing two
fabricated signals from a successful MockProvider run.
"""

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.extraction_run import ExtractionRun
from backend.app.models.source_document import SourceDocument
from backend.app.services.signals.extraction_run_service import (
    current_extraction_run_ids,
)


def make_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SourceDocument.__table__,
            ExtractionRun.__table__,
            ExtractedSignal.__table__,
        ],
    )

    return Session(engine)


def add_run(db: Session, *, document_id: int, provider: str, status: str, signals: int) -> int:
    run = ExtractionRun(
        source_document_id=document_id,
        model_provider=provider,
        model_name="m",
        status=status,
    )
    db.add(run)
    db.flush()

    for _ in range(signals):
        db.add(
            ExtractedSignal(
                source_document_id=document_id,
                extraction_run_id=run.id,
                signal_type="demand_increase",
                sentiment="positive",
                summary="s",
                confidence_level="high",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                time_horizon="medium_term",
            )
        )

    db.commit()

    return run.id


def shown(db: Session) -> int:
    return db.scalar(
        select(func.count(ExtractedSignal.id)).where(
            ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids())
        )
    )


def test_only_the_newest_run_of_a_document_is_shown() -> None:
    """Re-extracting replaces what a user sees rather than adding to it."""

    with make_session() as db:
        db.add(SourceDocument(title="t", source_type="note", raw_text="x"))
        db.commit()
        add_run(db, document_id=1, provider="ClaudeProvider", status="success", signals=3)
        add_run(db, document_id=1, provider="ClaudeProvider", status="success", signals=5)

        assert shown(db) == 5


def test_a_mock_run_never_supersedes_a_real_one() -> None:
    """The case that was already live: fabricated signals on display."""

    with make_session() as db:
        db.add(SourceDocument(title="t", source_type="note", raw_text="x"))
        db.commit()
        add_run(db, document_id=1, provider="ClaudeProvider", status="success", signals=2)
        add_run(db, document_id=1, provider="MockProvider", status="success", signals=2)

        assert shown(db) == 2


def test_a_failed_run_is_not_shown() -> None:
    with make_session() as db:
        db.add(SourceDocument(title="t", source_type="note", raw_text="x"))
        db.commit()
        add_run(db, document_id=1, provider="ClaudeProvider", status="success", signals=4)
        add_run(db, document_id=1, provider="ClaudeProvider", status="failed", signals=9)

        assert shown(db) == 4


def test_each_document_keeps_its_own_newest_run() -> None:
    """Grouped per document, so one document's re-extraction hides no other."""

    with make_session() as db:
        for _ in range(2):
            db.add(SourceDocument(title="t", source_type="note", raw_text="x"))
        db.commit()
        add_run(db, document_id=1, provider="ClaudeProvider", status="success", signals=1)
        add_run(db, document_id=2, provider="ClaudeProvider", status="success", signals=2)
        add_run(db, document_id=1, provider="ClaudeProvider", status="success", signals=7)

        assert shown(db) == 9
