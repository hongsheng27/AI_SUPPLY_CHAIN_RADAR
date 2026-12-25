"""Which judgments decide an assumption's evidence state.

A judgment points at a signal id, and re-extracting a document replaces that
document's signals. Judgments on the replaced generation stay on record but stop
counting, so an assumption is judged on the evidence the product shows today.
"""

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.extraction_run import ExtractionRun
from backend.app.models.source_document import SourceDocument
from backend.app.models.thesis import (
    InvestmentThesis,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.schemas.thesis import AssumptionEvidenceState
from backend.app.services.theses.thesis_service import (
    current_impacts_by_assumption,
    derive_assumption_evidence_state,
    find_missing_assumptions,
)


def make_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SourceDocument.__table__,
            ExtractionRun.__table__,
            ExtractedSignal.__table__,
            InvestmentThesis.__table__,
            ThesisAssumption.__table__,
            ThesisImpact.__table__,
        ],
    )

    return Session(engine)


def add_assumption(db: Session) -> ThesisAssumption:
    """One document to extract, and one thesis with one assumption to judge."""

    db.add(SourceDocument(title="t", source_type="note", raw_text="x"))
    thesis = InvestmentThesis(title="t")
    db.add(thesis)
    db.flush()
    assumption = ThesisAssumption(thesis_id=thesis.id, description="a")
    db.add(assumption)
    db.flush()

    return assumption


def extract(db: Session) -> int:
    """Extract document 1 again with a real run; return its one signal's id."""

    run = ExtractionRun(
        source_document_id=1,
        model_provider="ClaudeProvider",
        model_name="m",
        status="success",
    )
    db.add(run)
    db.flush()
    signal = ExtractedSignal(
        source_document_id=1,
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
    db.add(signal)
    db.flush()

    return signal.id


def judge(
    db: Session,
    assumption: ThesisAssumption,
    signal_id: int,
    impact: str,
) -> None:
    db.add(
        ThesisImpact(
            thesis_id=assumption.thesis_id,
            assumption_id=assumption.id,
            signal_id=signal_id,
            impact=impact,
            impact_weight="medium",
        )
    )
    db.flush()


def state(db: Session, assumption: ThesisAssumption) -> AssumptionEvidenceState:
    counted = current_impacts_by_assumption(db).get(assumption.id, [])

    return derive_assumption_evidence_state(counted)


def test_a_judgment_on_a_replaced_signal_stops_counting() -> None:
    """Supported until the document is re-extracted, missing after, still on record."""

    with make_session() as db:
        assumption = add_assumption(db)
        judge(db, assumption, extract(db), "support")

        assert state(db, assumption) == AssumptionEvidenceState.SUPPORTED

        extract(db)
        counted = current_impacts_by_assumption(db)

        assert state(db, assumption) == AssumptionEvidenceState.MISSING
        assert find_missing_assumptions([assumption], counted) == [assumption]
        assert db.scalar(select(func.count(ThesisImpact.id))) == 1


def test_only_the_current_generation_decides_the_state() -> None:
    """An old weaken and a new support make supported, not mixed."""

    with make_session() as db:
        assumption = add_assumption(db)
        judge(db, assumption, extract(db), "weaken")
        judge(db, assumption, extract(db), "support")

        assert state(db, assumption) == AssumptionEvidenceState.SUPPORTED
