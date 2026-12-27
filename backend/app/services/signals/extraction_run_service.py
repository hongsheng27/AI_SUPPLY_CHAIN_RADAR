from collections import deque
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field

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
from backend.app.schemas.extracted_signal import ExtractedSignalCreate
from backend.app.schemas.source_detail import RunStatus
from backend.app.services.documents.document_segmentation_service import (
    SegmentationError,
    default_segmentation_version,
    read_segment_text,
    segment_source_document,
)
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.graph.graph_mapping import map_signal_to_graph
from backend.app.services.signals.dedupe import build_dedupe_key, signal_priority
from backend.app.services.signals.extraction_service import (
    extract_signals_from_source,
)
from backend.app.services.signals.grounding import filter_grounded_signals

SEGMENT_ATTEMPTS = 2
# A document has 20 segments on average and 51 at most, at about 8 seconds each.
# One at a time, a long one takes longer than the 300 seconds the web server waits.
SEGMENTS_AT_ONCE = 8
# The prompt tells the model to answer "unknown" when a field cannot be determined,
# which is right for an enum and wrong for a company name: stored as written it
# becomes a company called unknown in the graph and on screen.
PLACEHOLDER_NAMES = frozenset({"unknown", "none", "n/a", "null", "未知", "-"})


@dataclass(frozen=True)
class SegmentInput:
    """One segment as plain values, so that a worker thread can read it.

    It could not read a database row: after a commit a row loads itself again
    through the session, and the session belongs to the main thread.
    """

    id: int
    index: int
    subject: str | None
    text: str
    metadata: dict[str, str | None]


@dataclass
class SegmentOutcome:
    """What came back for one segment. The tokens are those of every attempt."""

    segment: SegmentInput
    grounded: list[ExtractedSignalCreate] = field(default_factory=list)
    rejected: list[ExtractedSignalCreate] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    error: Exception | None = None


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


def stored_name(text: str | None) -> str | None:
    """A name, or None if the model said it could not tell."""

    if text is None or text.strip().lower() in PLACEHOLDER_NAMES:
        return None

    return text


def segment_input(source: SourceDocument, segment: DocumentSegment) -> SegmentInput:
    return SegmentInput(
        id=segment.id,
        index=segment.segment_index,
        subject=segment.subject,
        text=read_segment_text(source.raw_text or "", segment),
        metadata={
            **build_source_metadata(source),
            # Supplies the subject a segment omits. Not prepended to the text, because
            # the golden cases key on the segment text and are exhaustive for it.
            "section_subject": segment.subject,
        },
    )


def segments_to_extract(
    db: Session,
    source: SourceDocument,
    provider: LLMProvider,
    segmentation_version: str,
) -> list[SegmentInput]:
    """The document's segments, made first if it has none under this version."""

    segments = db.scalars(
        select(DocumentSegment)
        .where(
            DocumentSegment.segmentation_version == segmentation_version,
            DocumentSegment.source_document_id == source.id,
        )
        .order_by(DocumentSegment.segment_index)
    ).all()

    if not segments:
        segments = segment_source_document(
            db=db,
            source=source,
            provider=provider,
            segmentation_version=segmentation_version,
        )

    return [segment_input(source, segment) for segment in segments]


def extract_segment(segment: SegmentInput, provider: LLMProvider) -> SegmentOutcome:
    """The model call for one segment, tried twice. This runs on a worker thread.

    Tried again because a run makes many calls, and a brief failure in one should
    not discard the rest. The second failure is returned rather than raised, so
    that the tokens it used are still counted.

    Grounding compares against the segment rather than the whole document, which is
    stricter: evidence has to come from the text the model was actually shown.
    """

    outcome = SegmentOutcome(segment)

    for _ in range(SEGMENT_ATTEMPTS):
        provider.last_usage = None

        try:
            result = extract_signals_from_source(
                source_text=segment.text,
                source_metadata=segment.metadata,
                provider=provider,
            )
            outcome.grounded, outcome.rejected = filter_grounded_signals(
                source_text=segment.text,
                signals=result.signals,
            )
            outcome.error = None
        except Exception as error:  # noqa: BLE001 - the caller fails the run with it
            outcome.error = error

        usage = provider.last_usage or {}
        outcome.input_tokens += usage.get("input_tokens", 0)
        outcome.output_tokens += usage.get("output_tokens", 0)

        if outcome.error is None:
            break

    return outcome


def extract_segments(
    segments: list[SegmentInput],
    provider: LLMProvider,
    workers: int,
) -> list[SegmentOutcome]:
    """Extract several segments at once and return them in document order.

    Only extract_segment runs on the worker threads, each time with its own copy of
    the provider. After a failure no further segment is sent. The calls already out
    are waited for, because they are paid for and their tokens belong to the run.
    """

    waiting = deque(segments)
    in_flight: set[Future[SegmentOutcome]] = set()
    outcomes: list[SegmentOutcome] = []

    with ThreadPoolExecutor(max_workers=workers) as pool:
        while waiting or in_flight:
            while waiting and len(in_flight) < workers:
                in_flight.add(
                    pool.submit(
                        extract_segment, waiting.popleft(), provider.for_thread()
                    )
                )

            done, in_flight = wait(in_flight, return_when=FIRST_COMPLETED)

            for call in done:
                outcome = call.result()
                outcomes.append(outcome)

                if outcome.error is not None:
                    waiting.clear()

    return sorted(outcomes, key=lambda outcome: outcome.segment.index)


def keep_one_of_each_signal(
    outcomes: list[SegmentOutcome],
) -> list[tuple[int, ExtractedSignalCreate]]:
    """The signals to store, each with the id of the segment it came from.

    Deduplicated across the whole document, because the same signal identity can
    appear in several segments and the product counts it once. On equal priority
    the earlier segment keeps it, which is why the outcomes come in document order.
    """

    kept: dict[tuple, tuple[int, ExtractedSignalCreate]] = {}

    for outcome in outcomes:
        for signal in outcome.grounded:
            key = build_dedupe_key(signal)
            current = kept.get(key)

            if current is None or signal_priority(signal) > signal_priority(
                current[1]
            ):
                kept[key] = (outcome.segment.id, signal)

    return list(kept.values())


def recorded_prompt_version_id(db: Session) -> int:
    """The row that holds the extraction prompt this code sends, or a refusal.

    Matched on the text rather than taken as the newest row. The newest row
    describes what a run sends only if every edit was recorded, and nothing
    enforced that: an unrecorded edit used to be stored under the version before it.
    """

    prompt_version_id = db.scalar(
        select(PromptVersion.id)
        .where(
            PromptVersion.task_type == "signal_extraction",
            PromptVersion.prompt_text == EXTRACT_SIGNAL_PROMPT_TEMPLATE,
        )
        .order_by(PromptVersion.id.desc())
    )

    if prompt_version_id is None:
        raise ExtractionRunFailedError(
            run_id=None,
            message=(
                "The extraction template is not recorded in prompt_versions, so this "
                "run could not say which prompt produced it. Record it: "
                "python -m backend.scripts.register_prompt_version --all"
            ),
        )

    return prompt_version_id


def record_token_totals(run: ExtractionRun, outcomes: list[SegmentOutcome]) -> None:
    run.input_token_count = sum(outcome.input_tokens for outcome in outcomes)
    run.output_token_count = sum(outcome.output_tokens for outcome in outcomes)


def run_source_extraction(
    *,
    db: Session,
    source: SourceDocument,
    provider: LLMProvider,
    segmentation_version: str | None = None,
    workers: int = SEGMENTS_AT_ONCE,
) -> ExtractionRunOutcome:
    """Extract one document segment by segment, and segment it first if needed.

    Whole-document extraction missed material: probing a 17,000-character document
    segment by segment found three times as many distinct signals as the single call
    did, and long documents yielded about 1.9 times fewer signals per thousand
    characters than short ones.

    A document that cannot be segmented is refused rather than read in one call. That
    run would be recorded beside per-segment runs and counted with them, and the gap
    would look like the model finding less rather than being asked differently.

    One failed segment fails the run and nothing is kept, since a document with a
    part missing would look fully read.
    """

    source_id = source.id
    # Before segmenting, so that a run that would be refused pays for nothing.
    prompt_version_id = recorded_prompt_version_id(db)

    if segmentation_version is None:
        segmentation_version = default_segmentation_version(provider)

    try:
        segments = segments_to_extract(db, source, provider, segmentation_version)
    except SegmentationError as error:
        raise ExtractionRunFailedError(run_id=None, message=str(error)) from error

    extraction_run = ExtractionRun(
        source_document_id=source_id,
        prompt_version_id=prompt_version_id,
        model_provider=provider.__class__.__name__,
        model_name=getattr(provider, "model", "mock"),
        segmentation_version=segmentation_version,
        company_mapping_mode="resolved",
        status="running",
    )
    db.add(extraction_run)
    db.flush()
    # Read before the commit: reading it after would open a new transaction, and
    # that would stay open until the last model call is back.
    run_id = extraction_run.id
    db.commit()
    outcomes: list[SegmentOutcome] = []

    try:
        outcomes = extract_segments(segments, provider, workers)
        failed = next((outcome for outcome in outcomes if outcome.error), None)

        if failed is not None:
            raise RuntimeError(
                f"Segment {failed.segment.index} of document {source_id} failed "
                f"twice: {failed.error}"
            ) from failed.error

        kept = keep_one_of_each_signal(outcomes)
        resolver = CompanyResolver(db)

        for segment_id, signal in kept:
            company, node = map_signal_to_graph(db, signal, resolver=resolver)
            db.add(
                ExtractedSignal(
                    source_document_id=source_id,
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
        record_token_totals(run, outcomes)
        run.status = "success"
        run.raw_output = {
            "segmentation_version": segmentation_version,
            "segment_count": len(segments),
            # model_name alone cannot say whether the model reasoned first, and
            # with reasoning on or off the same model scored differently in R4.
            # None for a provider without the setting.
            "thinking_budget": getattr(provider, "thinking_budget", None),
            "segments": [
                {
                    "segment_index": outcome.segment.index,
                    "subject": outcome.segment.subject,
                    "grounded": [
                        signal.model_dump(mode="json") for signal in outcome.grounded
                    ],
                    "rejected_count": len(outcome.rejected),
                }
                for outcome in outcomes
            ],
        }
        db.commit()
        db.refresh(run)
        return ExtractionRunOutcome(
            run=run,
            persisted_signal_count=len(kept),
            rejected_signal_count=sum(len(outcome.rejected) for outcome in outcomes),
        )
    except Exception as exc:
        db.rollback()
        run = db.get(ExtractionRun, run_id)

        if run is not None:
            record_token_totals(run, outcomes)
            run.status = "failed"
            run.error_message = str(exc)
            db.commit()

            raise ExtractionRunFailedError(
                run_id=run_id,
                message=str(exc),
            ) from exc

        raise
