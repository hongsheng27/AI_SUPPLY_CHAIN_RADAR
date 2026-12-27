"""Asking the judge about one (assumption, signal) pair, and storing its answer.

The judge is a model. It is shown one assumption and one signal, and says
whether the signal supports the assumption, weakens it, or does neither.

It takes three steps, so a run can judge several pairs at once
(evidence_mapping_service): judge_request reads the rows, ask_judge only waits
on the model, and store_thesis_impact writes. The first and last need the
session and stay on its thread; ask_judge can run on any.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from backend.app.ai.prompts.map_thesis_impact import (
    THESIS_IMPACT_TOOL_NAME,
    build_thesis_impact_cache_prefix,
    build_thesis_impact_prompt,
    build_thesis_impact_tool,
)
from backend.app.ai.providers.base import LLMProvider
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.thesis import (
    InvestmentThesis,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.schemas.thesis import ThesisImpactCreate, ThesisImpactMappingResult
from backend.app.services.graph.graph_distance import calculate_graph_distance


def build_assumption_context(
    assumption: ThesisAssumption,
) -> dict:
    return {
        "description": assumption.description,
        "importance": assumption.importance,
    }


def build_signal_context(
    signal: ExtractedSignal,
) -> dict:
    return {
        "company": signal.company,
        "supply_chain_node": signal.supply_chain_node,
        "signal_type": signal.signal_type,
        "sentiment": signal.sentiment,
        "summary": signal.summary,
        "confidence_level": signal.confidence_level,
        "evidence_level": signal.evidence_level,
        "evidence_directness": signal.evidence_directness,
        "salience": signal.salience,
        "time_horizon": signal.time_horizon,
        "evidence_text": signal.evidence_text,
    }


@dataclass(frozen=True)
class JudgeRequest:
    """What the judge is asked about one pair, as plain text."""

    prompt: str
    # The head every call for the same assumption shares; "" when nothing can
    # be cached (build_thesis_impact_cache_prefix).
    cache_prefix: str


def judge_request(
    *,
    thesis: InvestmentThesis,
    assumption: ThesisAssumption,
    signal: ExtractedSignal,
) -> JudgeRequest:
    if assumption.thesis_id != thesis.id:
        raise ValueError("The assumption does not belong to the specified thesis.")

    assumption_context = build_assumption_context(assumption)

    return JudgeRequest(
        prompt=build_thesis_impact_prompt(
            thesis_title=thesis.title,
            assumption=assumption_context,
            signal=build_signal_context(signal),
        ),
        # Rules, title and assumption repeat on every call for this assumption;
        # whether the cache is read shows in the provider's usage.
        cache_prefix=build_thesis_impact_cache_prefix(
            thesis_title=thesis.title,
            assumption=assumption_context,
        ),
    )


def ask_judge(
    request: JudgeRequest,
    provider: LLMProvider,
) -> ThesisImpactMappingResult:
    """The judge's answer, checked against its schema. Reads no database."""

    raw_result = provider.generate_tool_input(
        prompt=request.prompt,
        tool=build_thesis_impact_tool(),
        tool_name=THESIS_IMPACT_TOOL_NAME,
        cache_prefix=request.cache_prefix,
    )

    return ThesisImpactMappingResult.model_validate(raw_result)


def map_signal_to_assumption(
    *,
    thesis: InvestmentThesis,
    assumption: ThesisAssumption,
    signal: ExtractedSignal,
    provider: LLMProvider,
) -> ThesisImpactMappingResult:
    return ask_judge(
        judge_request(thesis=thesis, assumption=assumption, signal=signal),
        provider,
    )


def store_thesis_impact(
    *,
    db: Session,
    thesis: InvestmentThesis,
    assumption: ThesisAssumption,
    signal: ExtractedSignal,
    result: ThesisImpactMappingResult,
) -> ThesisImpact:
    """Write the judge's answer for one pair; flushed, not committed."""

    impact_input = ThesisImpactCreate(
        thesis_id=thesis.id,
        assumption_id=assumption.id,
        signal_id=signal.id,
        graph_distance=calculate_graph_distance(db=db, thesis=thesis, signal=signal),
        **result.model_dump(mode="json"),
    )

    thesis_impact = ThesisImpact(
        **impact_input.model_dump(mode="json"),
    )
    db.add(thesis_impact)
    db.flush()

    return thesis_impact


def create_thesis_impact(
    *,
    db: Session,
    thesis: InvestmentThesis,
    assumption: ThesisAssumption,
    signal: ExtractedSignal,
    provider: LLMProvider,
) -> ThesisImpact:
    """Judge one pair and write the answer, all on the caller's thread."""

    return store_thesis_impact(
        db=db,
        thesis=thesis,
        assumption=assumption,
        signal=signal,
        result=map_signal_to_assumption(
            thesis=thesis,
            assumption=assumption,
            signal=signal,
            provider=provider,
        ),
    )
