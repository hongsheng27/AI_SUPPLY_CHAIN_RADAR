import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.core.database import Base
from backend.app.models.company import Company
from backend.app.models.company_alias import CompanyAlias
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.extraction_run import ExtractionRun
from backend.app.models.prompt_version import PromptVersion
from backend.app.models.source_document import SourceDocument
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.services.signals.extraction_run_service import (
    ExtractionRunFailedError,
    build_source_metadata,
    get_latest_successful_run_ids_by_source,
    run_source_extraction,
)
from backend.tests.helpers import (
    add_whole_document_segments,
    register_extraction_template,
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

    from backend.app.services.signals.extraction_run_service import stored_name

    assert stored_name("unknown") is None
    assert stored_name(" Unknown ") is None
    assert stored_name("未知") is None
    assert stored_name(None) is None
    assert stored_name("Micron") == "Micron"
    assert stored_name("Unknown Semiconductor") == "Unknown Semiconductor"


class EmptyExtractionProvider(LLMProvider):
    model = "mock-empty"

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict,
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict:
        return {"signals": []}


EXTRACTION_TABLES = [
    SourceDocument.__table__,
    PromptVersion.__table__,
    ExtractionRun.__table__,
    DocumentSegment.__table__,
    CompanyAlias.__table__,
    Company.__table__,
    SupplyChainNode.__table__,
]


def add_segmented_source(db: Session) -> SourceDocument:
    source = SourceDocument(
        id=1,
        title="Report A",
        source_type="industry_report",
        raw_text="Report A text.",
    )
    db.add(source)
    db.flush()
    add_whole_document_segments(db)

    return source


def test_a_run_records_the_version_it_sent_rather_than_the_newest() -> None:
    """The newest row is a different prompt whenever the template in code is not
    the last one registered: an edit not registered yet, or a revert."""

    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=EXTRACTION_TABLES)

    with Session(engine) as db:
        source = add_segmented_source(db)
        sent = register_extraction_template(db)
        db.add(
            PromptVersion(
                name="extract_signals",
                version="newer",
                task_type="signal_extraction",
                prompt_text="A template the code does not render.",
            )
        )
        db.commit()

        outcome = run_source_extraction(
            db=db,
            source=source,
            provider=EmptyExtractionProvider(),
        )

        assert outcome.run.prompt_version_id == sent.id

    engine.dispose()


class ReasoningExtractionProvider(EmptyExtractionProvider):
    thinking_budget = 2048


@pytest.mark.parametrize(
    ("provider", "expected"),
    [(ReasoningExtractionProvider(), 2048), (EmptyExtractionProvider(), None)],
)
def test_a_run_records_whether_the_model_reasoned(provider, expected) -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=EXTRACTION_TABLES)

    with Session(engine) as db:
        source = add_segmented_source(db)
        register_extraction_template(db)
        db.commit()

        outcome = run_source_extraction(db=db, source=source, provider=provider)

        assert outcome.run.raw_output["thinking_budget"] == expected

    engine.dispose()


def test_an_unregistered_template_is_refused_before_a_run_exists() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=EXTRACTION_TABLES)

    with Session(engine) as db:
        source = add_segmented_source(db)
        db.add(
            PromptVersion(
                name="extract_signals",
                version="v1",
                task_type="signal_extraction",
                prompt_text="An earlier template.",
            )
        )
        db.commit()

        with pytest.raises(
            ExtractionRunFailedError,
            match="register_prompt_version",
        ) as exc_info:
            run_source_extraction(
                db=db,
                source=source,
                provider=EmptyExtractionProvider(),
            )

        persisted_run_count = len(db.scalars(select(ExtractionRun)).all())

    assert exc_info.value.run_id is None
    assert persisted_run_count == 0
    engine.dispose()
