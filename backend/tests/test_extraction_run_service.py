from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models.extraction_run import ExtractionRun
from backend.app.models.prompt_version import PromptVersion
from backend.app.models.source_document import SourceDocument
from backend.app.services.extraction_run_service import (
    build_source_metadata,
    get_latest_successful_run_ids_by_source,
)


def test_build_source_metadata_includes_persisted_context() -> None:
    source = SourceDocument(
        title="英特爾(INTC)：財報電話會議摘要",
        source_name="定錨產業筆記",
        source_type="earnings_call",
        url="https://example.com/intel-call-summary",
        published_at="2026-07-24",
        retrieved_at="2026-08-04",
        language="zh_tw",
        region="us",
        raw_text="Grounded source text.",
    )

    assert build_source_metadata(source) == {
        "title": "英特爾(INTC)：財報電話會議摘要",
        "source_name": "定錨產業筆記",
        "source_type": "earnings_call",
        "url": "https://example.com/intel-call-summary",
        "published_at": "2026-07-24",
        "retrieved_at": "2026-08-04",
        "language": "zh_tw",
        "region": "us",
    }


def test_get_latest_successful_run_ids_by_source() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SourceDocument.__table__,
            PromptVersion.__table__,
            ExtractionRun.__table__,
        ],
    )

    with Session(engine) as db:
        db.add_all(
            [
                SourceDocument(
                    id=1,
                    title="Report A",
                    source_type="industry_report",
                    raw_text="Report A text.",
                ),
                SourceDocument(
                    id=2,
                    title="Report B",
                    source_type="industry_report",
                    raw_text="Report B text.",
                ),
            ]
        )
        db.flush()
        db.add_all(
            [
                ExtractionRun(
                    id=10,
                    source_document_id=1,
                    model_provider="MockProvider",
                    model_name="mock",
                    status="failed",
                ),
                ExtractionRun(
                    id=11,
                    source_document_id=1,
                    model_provider="MockProvider",
                    model_name="mock",
                    status="success",
                ),
                ExtractionRun(
                    id=13,
                    source_document_id=1,
                    model_provider="MockProvider",
                    model_name="mock",
                    status="success",
                ),
                ExtractionRun(
                    id=12,
                    source_document_id=2,
                    model_provider="MockProvider",
                    model_name="mock",
                    status="failed",
                ),
                ExtractionRun(
                    id=14,
                    source_document_id=2,
                    model_provider="ClaudeProvider",
                    model_name="claude-test",
                    status="success",
                ),
            ]
        )
        db.commit()

        mock_result = get_latest_successful_run_ids_by_source(
            db,
            model_provider="MockProvider",
        )
        claude_result = get_latest_successful_run_ids_by_source(
            db,
            model_provider="ClaudeProvider",
        )

    assert mock_result == {1: 13}
    assert claude_result == {2: 14}
    engine.dispose()


def test_a_field_the_model_could_not_determine_is_stored_as_null() -> None:
    """The prompt asks for "unknown" when a field cannot be determined.

    Right for an enum, wrong for a name: stored as written it becomes a company
    called unknown in the graph and on screen.
    """

    from backend.app.services.extraction_run_service import stored_name

    assert stored_name("unknown") is None
    assert stored_name(" Unknown ") is None
    assert stored_name("未知") is None
    assert stored_name(None) is None
    assert stored_name("Micron") == "Micron"
    assert stored_name("Unknown Semiconductor") == "Unknown Semiconductor"
