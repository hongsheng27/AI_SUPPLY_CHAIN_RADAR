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
from backend.app.services.documents.batch_source_selection_service import (
    SourceDocumentsNotFoundError,
)
from backend.app.services.signals.batch_extraction_service import (
    run_batch_source_extraction,
)
from backend.tests.helpers import (
    add_whole_document_segments,
    register_extraction_template,
)


class SelectiveExtractionProvider(LLMProvider):
    model = "mock-selective"

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict,
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict:
        if "FAIL THIS SOURCE" in prompt:
            raise RuntimeError("Selective provider failure.")

        return {"signals": []}


def test_batch_extraction_skips_isolates_failure_and_continues() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SourceDocument.__table__,
            PromptVersion.__table__,
            ExtractionRun.__table__,
            DocumentSegment.__table__,
            CompanyAlias.__table__,
            Company.__table__,
            SupplyChainNode.__table__,
        ],
    )

    with Session(engine) as db:
        db.add_all(
            [
                SourceDocument(
                    id=1,
                    title="Already extracted",
                    source_type="industry_report",
                    raw_text="Previously extracted text.",
                ),
                SourceDocument(
                    id=2,
                    title="First success",
                    source_type="industry_report",
                    raw_text="First successful source.",
                ),
                SourceDocument(
                    id=3,
                    title="Expected failure",
                    source_type="industry_report",
                    raw_text="FAIL THIS SOURCE",
                ),
                SourceDocument(
                    id=4,
                    title="Success after failure",
                    source_type="industry_report",
                    raw_text="This source must still run.",
                ),
            ]
        )
        db.flush()
        db.add(
            ExtractionRun(
                id=10,
                source_document_id=1,
                model_provider="SelectiveExtractionProvider",
                model_name="mock",
                status="success",
            )
        )
        db.add(
            ExtractionRun(
                id=9,
                source_document_id=2,
                model_provider="MockProvider",
                model_name="mock",
                status="success",
            )
        )
        add_whole_document_segments(db)
        register_extraction_template(db)
        db.commit()

        response = run_batch_source_extraction(
            db=db,
            provider=SelectiveExtractionProvider(),
        )

        persisted_runs = db.scalars(
            select(ExtractionRun).order_by(ExtractionRun.id)
        ).all()

    assert response.status == "partial"
    assert response.total == 4
    assert response.succeeded == 2
    assert response.failed == 1
    assert response.skipped == 1
    assert [result.status for result in response.results] == [
        "skipped",
        "success",
        "failed",
        "success",
    ]
    assert response.results[0].extraction_run_id == 10
    assert response.results[2].extraction_run_id is not None
    # The message now names the segment and says the retry was used, which is
    # the point of extracting per segment; the provider's reason is still carried.
    assert "Selective provider failure." in response.results[2].error_message
    assert "failed twice" in response.results[2].error_message
    assert persisted_runs[-1].source_document_id == 4
    assert persisted_runs[-1].status == "success"
    engine.dispose()


def test_batch_extraction_processes_only_requested_sources_in_request_order() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SourceDocument.__table__,
            PromptVersion.__table__,
            ExtractionRun.__table__,
            DocumentSegment.__table__,
            CompanyAlias.__table__,
            Company.__table__,
            SupplyChainNode.__table__,
        ],
    )

    with Session(engine) as db:
        db.add_all(
            [
                SourceDocument(
                    id=1,
                    title="Not selected",
                    source_type="industry_report",
                    raw_text="This source must not run.",
                ),
                SourceDocument(
                    id=2,
                    title="Selected second",
                    source_type="industry_report",
                    raw_text="Second selected source.",
                ),
                SourceDocument(
                    id=3,
                    title="Selected first",
                    source_type="industry_report",
                    raw_text="First selected source.",
                ),
            ]
        )
        add_whole_document_segments(db)
        register_extraction_template(db)
        db.commit()

        response = run_batch_source_extraction(
            db=db,
            provider=SelectiveExtractionProvider(),
            source_ids=[3, 2],
        )

        persisted_source_ids = db.scalars(
            select(ExtractionRun.source_document_id).order_by(
                ExtractionRun.id
            )
        ).all()

    assert response.total == 2
    assert [result.source_id for result in response.results] == [3, 2]
    assert persisted_source_ids == [3, 2]
    engine.dispose()


def test_batch_extraction_rejects_missing_requested_source_before_running() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SourceDocument.__table__,
            PromptVersion.__table__,
            ExtractionRun.__table__,
            DocumentSegment.__table__,
            CompanyAlias.__table__,
            Company.__table__,
            SupplyChainNode.__table__,
        ],
    )

    with Session(engine) as db:
        db.add(
            SourceDocument(
                id=1,
                title="Existing source",
                source_type="industry_report",
                raw_text="Existing source text.",
            )
        )
        add_whole_document_segments(db)
        db.commit()

        with pytest.raises(SourceDocumentsNotFoundError) as exc_info:
            run_batch_source_extraction(
                db=db,
                provider=SelectiveExtractionProvider(),
                source_ids=[1, 999],
            )

        persisted_run_count = len(db.scalars(select(ExtractionRun)).all())

    assert exc_info.value.source_ids == [999]
    assert persisted_run_count == 0
    engine.dispose()


@pytest.mark.parametrize(
    ("segmented", "registered", "message"),
    [
        (False, True, "The segmentation template is not recorded"),
        (True, False, "The extraction template is not recorded"),
    ],
    ids=["unrecorded_segmentation_prompt", "unrecorded_extraction_prompt"],
)
def test_batch_extraction_reports_a_refusal_as_that_source_failing(
    segmented: bool,
    registered: bool,
    message: str,
) -> None:
    """A run refused before its row exists fails one source, not the batch.

    The refusal has no run id to report. It used to report 0, which the response
    schema rejects -- raised inside the except clause, so the whole batch failed.
    """

    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SourceDocument.__table__,
            PromptVersion.__table__,
            ExtractionRun.__table__,
            DocumentSegment.__table__,
            CompanyAlias.__table__,
            Company.__table__,
            SupplyChainNode.__table__,
        ],
    )

    with Session(engine) as db:
        db.add(
            SourceDocument(
                id=1,
                title="Refused source",
                source_type="industry_report",
                raw_text="Refused source text.",
            )
        )
        db.flush()

        if segmented:
            add_whole_document_segments(db)

        if registered:
            register_extraction_template(db)

        db.commit()

        response = run_batch_source_extraction(
            db=db,
            provider=SelectiveExtractionProvider(),
        )
        persisted_run_count = len(db.scalars(select(ExtractionRun)).all())

    assert response.status == "failed"
    assert response.results[0].status == "failed"
    assert response.results[0].extraction_run_id is None
    assert message in response.results[0].error_message
    assert persisted_run_count == 0
    engine.dispose()
