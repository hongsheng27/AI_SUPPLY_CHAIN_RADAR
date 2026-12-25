from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.ai.prompts.extract_signal import EXTRACT_SIGNAL_PROMPT_TEMPLATE
from backend.app.ai.providers.base import LLMProvider
from backend.app.models import (
    DocumentSegment,
    ExtractedSignal,
    ExtractionRun,
    PromptVersion,
    SourceDocument,
)
from backend.app.schemas.source_detail import RunStatus
from backend.app.services.documents.document_segmentation_service import (
    DEFAULT_SEGMENTATION_VERSION,
    read_segment_text,
)
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.graph.graph_mapping import map_signal_to_graph
from backend.app.services.signals.dedupe import build_dedupe_key, signal_priority
from backend.app.services.signals.extraction_service import (
    extract_signals_from_source,
)
from backend.app.services.signals.grounding import filter_grounded_signals


@dataclass(frozen=True)
class ExtractionRunOutcome:
    run: ExtractionRun
    persisted_signal_count: int
    rejected_signal_count: int


class ExtractionRunFailedError(RuntimeError):
    def __init__(self, *, run_id: int | None, message: str) -> None:
        super().__init__(message)
        # None when the run was refused before its row existed. Not 0: callers
        # report this as a run id, and the batch response rejects 0, which took the
        # whole batch down instead of failing one source.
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
    """Record the usage of the provider's most recent call.

    For a run that makes one call. A run reading many segments has to accumulate
    instead -- see accumulate_usage -- because last_usage is overwritten per call
    and reading it at the end reports one segment as though it were the document.
    """

    usage = provider.last_usage

    if usage is None:
        return

    run.input_token_count = usage["input_tokens"]
    run.output_token_count = usage["output_tokens"]


def accumulate_usage(totals: dict[str, int], provider: LLMProvider) -> None:
    """Add the last call's usage to a running total."""

    usage = provider.last_usage

    if usage is None:
        return

    totals["input_tokens"] += usage["input_tokens"]
    totals["output_tokens"] += usage["output_tokens"]


SEGMENT_RETRY_ATTEMPTS = 2
# The prompt tells the model to answer "unknown" when a field cannot be determined,
# which is right for an enum and wrong for a company name: stored as written it
# becomes a company called unknown in the graph and on screen.
PLACEHOLDER_NAMES = frozenset({"unknown", "none", "n/a", "null", "未知", "-"})


def stored_name(text: str | None) -> str | None:
    """A name, or None if the model said it could not tell."""

    if text is None or text.strip().lower() in PLACEHOLDER_NAMES:
        return None

    return text


def extract_from_segment(
    *,
    source: SourceDocument,
    segment: DocumentSegment,
    provider: LLMProvider,
) -> tuple[list, list]:
    """One segment, retried once, returning grounded and rejected signals.

    Retried because a run reads hundreds of segments and a transient API failure
    should not discard the rest. Grounding compares against the segment rather than
    the whole document, which is stricter: evidence has to come from the text the
    model was actually shown.
    """

    text = read_segment_text(source.raw_text or "", segment)
    metadata = {
        **build_source_metadata(source),
        # Supplies the subject a segment omits. Not prepended to the text, because
        # the golden cases key on the segment text and are exhaustive for it.
        "section_subject": segment.subject,
    }
    last_error: Exception | None = None

    for _ in range(SEGMENT_RETRY_ATTEMPTS):
        try:
            result = extract_signals_from_source(
                source_text=text,
                source_metadata=metadata,
                provider=provider,
            )

            return filter_grounded_signals(source_text=text, signals=result.signals)
        except Exception as error:  # noqa: BLE001 - retried, then re-raised below
            last_error = error

    raise RuntimeError(
        f"Segment {segment.segment_index} of document {source.id} failed twice: "
        f"{last_error}"
    ) from last_error


def run_source_extraction(
    *,
    db: Session,
    source: SourceDocument,
    provider: LLMProvider,
    segmentation_version: str = DEFAULT_SEGMENTATION_VERSION,
) -> ExtractionRunOutcome:
    """Extract one document, one segment at a time.

    Whole-document extraction missed material: probing a 17,000-character document
    segment by segment found three times as many distinct signals as the single call
    did, and long documents yielded about 1.9 times fewer signals per thousand
    characters than short ones.

    Refuses an unsegmented document rather than falling back to one call. A run that
    quietly read a whole document would be recorded beside per-segment runs and
    counted with them, and the gap would look like the model finding less rather
    than being asked differently.
    """

    segments = list(
        db.scalars(
            select(DocumentSegment)
            .where(
                DocumentSegment.segmentation_version == segmentation_version,
                DocumentSegment.source_document_id == source.id,
            )
            .order_by(DocumentSegment.segment_index)
        ).all()
    )

    if not segments:
        raise ExtractionRunFailedError(
            run_id=None,
            message=(
                f"Document {source.id} has no segments under "
                f"{segmentation_version!r}. Run backend.scripts."
                "segment_source_documents first; extracting the whole document "
                "instead would record a different kind of result under the same "
                "kind of run."
            ),
        )

    # Matched on the text rather than taken as the newest row. The run sends the
    # template in code, and the newest row describes that only if every edit was
    # registered -- nothing enforced it, so an unregistered edit was recorded under
    # the version before it.
    prompt_version = db.scalar(
        select(PromptVersion)
        .where(
            PromptVersion.task_type == "signal_extraction",
            PromptVersion.prompt_text == EXTRACT_SIGNAL_PROMPT_TEMPLATE,
        )
        .order_by(PromptVersion.id.desc())
    )

    if prompt_version is None:
        raise ExtractionRunFailedError(
            run_id=None,
            message=(
                "The extraction template is not recorded in prompt_versions, so this "
                "run could not say which prompt produced it. Register it first: "
                "backend.scripts.register_prompt_version --task signal_extraction "
                "--version <label>."
            ),
        )

    extraction_run = ExtractionRun(
        source_document_id=source.id,
        prompt_version_id=prompt_version.id,
        model_provider=provider.__class__.__name__,
        model_name=getattr(provider, "model", "mock"),
        segmentation_version=segmentation_version,
        company_mapping_mode="resolved",
        status="running",
    )
    db.add(extraction_run)
    db.flush()
    db.commit()
    run_id = extraction_run.id

    try:
        per_segment: list[dict] = []
        grounded_by_segment: list[tuple[int, list]] = []
        rejected_total = 0
        # Accumulated per segment: last_usage holds only the most recent call, so
        # reading it once at the end would report one segment as the whole document.
        usage_totals = {"input_tokens": 0, "output_tokens": 0}

        for segment in segments:
            grounded, rejected = extract_from_segment(
                source=source,
                segment=segment,
                provider=provider,
            )
            accumulate_usage(usage_totals, provider)
            rejected_total += len(rejected)
            grounded_by_segment.append((segment.id, grounded))
            per_segment.append(
                {
                    "segment_index": segment.segment_index,
                    "subject": segment.subject,
                    "grounded": [signal.model_dump(mode="json") for signal in grounded],
                    "rejected_count": len(rejected),
                }
            )

        # Deduplicated across the whole document, because the same signal identity
        # can appear in several segments and the product counts it once. Which
        # segment keeps it is decided by the same priority rule as before.
        keep_by_key: dict[tuple, tuple[int, object]] = {}

        for segment_id, grounded in grounded_by_segment:
            for signal in grounded:
                key = build_dedupe_key(signal)
                current = keep_by_key.get(key)

                if current is None or signal_priority(signal) > signal_priority(
                    current[1]
                ):
                    keep_by_key[key] = (segment_id, signal)

        resolver = CompanyResolver(db)

        for segment_id, signal in keep_by_key.values():
            company, node = map_signal_to_graph(db, signal, resolver=resolver)
            db.add(
                ExtractedSignal(
                    source_document_id=source.id,
                    extraction_run_id=run_id,
                    segment_id=segment_id,
                    company_id=company.id if company else None,
                    node_id=node.id if node else None,
                    company=stored_name(signal.company),
                    supply_chain_node=stored_name(signal.supply_chain_node),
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
        run.input_token_count = usage_totals["input_tokens"]
        run.output_token_count = usage_totals["output_tokens"]
        run.status = "success"
        run.raw_output = {
            "segmentation_version": segmentation_version,
            "segment_count": len(segments),
            # model_name alone cannot say whether the model reasoned first, and
            # with reasoning on or off the same model scored differently in R4.
            # None for a provider without the setting.
            "thinking_budget": getattr(provider, "thinking_budget", None),
            "segments": per_segment,
        }
        db.commit()
        db.refresh(run)
        return ExtractionRunOutcome(
            run=run,
            persisted_signal_count=len(keep_by_key),
            rejected_signal_count=rejected_total,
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
