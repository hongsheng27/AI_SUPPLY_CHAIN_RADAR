from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.models import (
    ExtractedSignal,
    ExtractionRun,
    PromptVersion,
    SourceDocument,
)
from backend.app.schemas.source_detail import RunStatus
from backend.app.services.dedupe import dedupe_signals
from backend.app.services.extraction_service import (
    extract_signals_from_source,
)
from backend.app.services.graph_mapping import map_signal_to_graph
from backend.app.services.grounding import filter_grounded_signals


@dataclass(frozen=True)
class ExtractionRunOutcome:
    run: ExtractionRun
    persisted_signal_count: int
    rejected_signal_count: int


class ExtractionRunFailedError(RuntimeError):
    def __init__(self, *, run_id: int, message: str) -> None:
        super().__init__(message)
        self.run_id = run_id


def build_source_metadata(source: SourceDocument) -> dict[str, str | None]:
    return {
        "title": source.title,
        "source_name": source.source_name,
        "source_type": source.source_type,
        "url": source.url,
        "published_at": source.published_at,
        "retrieved_at": source.retrieved_at,
        "language": source.language,
        "region": source.region,
    }


MOCK_PROVIDER_NAME = "MockProvider"


def current_extraction_run_ids():
    """The runs whose signals the product shows: newest real one per document.

    Every read path has to filter on this. Without it the product displays every
    generation of every document at once, and re-extracting a document adds a
    parallel set of signals rather than replacing them.

    It was already wrong before any re-extraction: document 2 carried a successful
    MockProvider run alongside a real one, so two fabricated signals were on
    display and counted among the corpus total.

    Returned as a statement rather than a dict so it can sit inside an IN clause,
    which is what the aggregate counts over the whole corpus need.
    """

    return (
        select(func.max(ExtractionRun.id))
        .where(
            ExtractionRun.status == RunStatus.SUCCESS,
            ExtractionRun.model_provider != MOCK_PROVIDER_NAME,
        )
        .group_by(ExtractionRun.source_document_id)
    )


def get_latest_successful_run_ids_by_source(
    db: Session,
    *,
    model_provider: str,
) -> dict[int, int]:
    statement = (
        select(
            ExtractionRun.source_document_id,
            func.max(ExtractionRun.id),
        )
        .where(
            ExtractionRun.status == RunStatus.SUCCESS,
            ExtractionRun.model_provider == model_provider,
        )
        .group_by(ExtractionRun.source_document_id)
    )

    return dict(db.execute(statement).all())


def apply_provider_usage(
    *,
    run: ExtractionRun,
    provider: LLMProvider,
) -> None:
    usage = provider.last_usage

    if usage is None:
        return

    run.input_token_count = usage["input_tokens"]
    run.output_token_count = usage["output_tokens"]


def run_source_extraction(
    *,
    db: Session,
    source: SourceDocument,
    provider: LLMProvider,
) -> ExtractionRunOutcome:
    prompt_version = db.scalar(
        select(PromptVersion)
        .where(PromptVersion.task_type == "signal_extraction")
        .order_by(PromptVersion.id.desc())
    )
    extraction_run = ExtractionRun(
        source_document_id=source.id,
        prompt_version_id=(prompt_version.id if prompt_version else None),
        model_provider=provider.__class__.__name__,
        model_name=getattr(provider, "model", "mock"),
        status="running",
    )
    db.add(extraction_run)
    db.flush()
    db.commit()
    run_id = extraction_run.id

    try:
        extraction_result = extract_signals_from_source(
            source_text=source.raw_text,
            source_metadata=build_source_metadata(source),
            provider=provider,
        )
        grounded, rejected = filter_grounded_signals(
            source_text=source.raw_text,
            signals=extraction_result.signals,
        )
        deduped = dedupe_signals(grounded)

        for signal in deduped:
            company, node = map_signal_to_graph(db, signal)
            db.add(
                ExtractedSignal(
                    source_document_id=source.id,
                    extraction_run_id=run_id,
                    company_id=company.id if company else None,
                    node_id=node.id if node else None,
                    company=signal.company,
                    supply_chain_node=signal.supply_chain_node,
                    signal_type=signal.signal_type.value,
                    sentiment=signal.sentiment.value,
                    summary=signal.summary,
                    confidence_level=signal.confidence_level.value,
                    evidence_level=signal.evidence_level.value,
                    evidence_directness=signal.evidence_directness.value,
                    salience=signal.salience.value,
                    time_horizon=signal.time_horizon.value,
                    evidence_text=signal.evidence_text,
                )
            )

        run = db.get(ExtractionRun, run_id)
        if run is None:
            raise RuntimeError("ExtractionRun disappeared during processing.")
        apply_provider_usage(
            run=run,
            provider=provider,
        )
        run.status = "success"
        run.raw_output = extraction_result.model_dump(mode="json")
        db.commit()
        db.refresh(run)
        return ExtractionRunOutcome(
            run=run,
            persisted_signal_count=len(deduped),
            rejected_signal_count=len(rejected),
        )
    except Exception as exc:
        db.rollback()
        run = db.get(ExtractionRun, run_id)

        if run is not None:
            apply_provider_usage(
                run=run,
                provider=provider,
            )
            run.status = "failed"
            run.error_message = str(exc)
            db.commit()

            raise ExtractionRunFailedError(
                run_id=run_id,
                message=str(exc),
            ) from exc

        raise
