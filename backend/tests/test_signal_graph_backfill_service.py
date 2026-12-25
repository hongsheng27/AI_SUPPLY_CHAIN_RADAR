from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models import (
    Company,
    ExtractedSignal,
    ExtractionRun,
    PromptVersion,
    SourceDocument,
    SupplyChainNode,
)
from backend.app.services.signals.signal_graph_backfill_service import (
    backfill_latest_signal_graph_mapping,
)

TEST_TABLES = [
    Company.__table__,
    SupplyChainNode.__table__,
    SourceDocument.__table__,
    PromptVersion.__table__,
    ExtractionRun.__table__,
    ExtractedSignal.__table__,
]


def make_signal(
    *,
    signal_id: int,
    run_id: int,
    company: str | None,
    node: str | None,
) -> ExtractedSignal:
    return ExtractedSignal(
        id=signal_id,
        source_document_id=1,
        extraction_run_id=run_id,
        company=company,
        supply_chain_node=node,
        signal_type="capacity_expansion",
        sentiment="positive",
        summary="Grounded summary.",
        confidence_level="high",
        evidence_level="primary",
        evidence_directness="direct",
        salience="high",
        time_horizon="medium_term",
        evidence_text="Grounded evidence.",
    )


def test_backfill_is_dry_run_by_default_and_apply_is_idempotent() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=TEST_TABLES)

    try:
        with Session(engine) as db:
            company = Company(id=1, ticker="INTC", name="Intel")
            node = SupplyChainNode(id=1, name="Advanced Node")
            source = SourceDocument(
                id=1,
                title="Intel report",
                source_type="earnings_call",
                raw_text="Grounded evidence.",
            )
            db.add_all([company, node, source])
            db.flush()
            db.add_all(
                [
                    ExtractionRun(
                        id=1,
                        source_document_id=1,
                        model_provider="ClaudeProvider",
                        model_name="claude-test",
                        status="success",
                    ),
                    ExtractionRun(
                        id=2,
                        source_document_id=1,
                        model_provider="ClaudeProvider",
                        model_name="claude-test",
                        status="success",
                    ),
                    ExtractionRun(
                        id=3,
                        source_document_id=1,
                        model_provider="ClaudeProvider",
                        model_name="claude-test",
                        status="failed",
                    ),
                ]
            )
            db.flush()
            older_signal = make_signal(
                signal_id=1,
                run_id=1,
                company="Intel",
                node="Advanced Node",
            )
            latest_signal = make_signal(
                signal_id=2,
                run_id=2,
                company="Intel",
                node="Advanced Node",
            )
            unresolved_signal = make_signal(
                signal_id=3,
                run_id=2,
                company="台積電",
                node=None,
            )
            db.add_all([older_signal, latest_signal, unresolved_signal])
            db.commit()

            dry_run = backfill_latest_signal_graph_mapping(
                db,
                provider_name="ClaudeProvider",
            )

            assert dry_run.inspected_signal_count == 2
            assert dry_run.company_update_count == 1
            assert dry_run.node_update_count == 1
            assert dry_run.company_unmapped_after_count == 1
            assert dry_run.node_unmapped_after_count == 1
            assert latest_signal.company_id is None
            assert latest_signal.node_id is None
            assert older_signal.company_id is None

            applied = backfill_latest_signal_graph_mapping(
                db,
                provider_name="ClaudeProvider",
                apply=True,
            )
            db.refresh(latest_signal)
            db.refresh(older_signal)

            assert applied.company_update_count == 1
            assert applied.node_update_count == 1
            assert latest_signal.company_id == company.id
            assert latest_signal.node_id == node.id
            assert older_signal.company_id is None

            repeated = backfill_latest_signal_graph_mapping(
                db,
                provider_name="ClaudeProvider",
                apply=True,
            )

            assert repeated.company_update_count == 0
            assert repeated.node_update_count == 0
    finally:
        Base.metadata.drop_all(bind=engine, tables=reversed(TEST_TABLES))
        engine.dispose()
