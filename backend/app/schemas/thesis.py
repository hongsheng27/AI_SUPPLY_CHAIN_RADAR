from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.extracted_signal import ConfidenceLevel


class ThesisStatus(StrEnum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    ARCHIVED = "archived"


class ImpactWeight(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class ThesisImpactType(StrEnum):
    SUPPORT = "support"
    WEAKEN = "weaken"
    NEUTRAL = "neutral"
    UNCLEAR = "unclear"


class GraphDistance(StrEnum):
    DIRECT = "direct"
    ONE_HOP = "one_hop"
    MULTI_HOP = "multi_hop"
    UNCLEAR = "unclear"


class InvestmentThesisCreate(BaseModel):
    title: str = Field(min_length=1)
    description: str | None = None
    related_node_id: int | None = None
    raw_narrative: str | None = None
    status: ThesisStatus = ThesisStatus.DRAFT


class ThesisAssumptionCreate(BaseModel):
    thesis_id: int
    description: str = Field(min_length=1)
    related_node_id: int | None = None
    importance: ImpactWeight = ImpactWeight.MEDIUM


class ThesisImpactCreate(BaseModel):
    thesis_id: int
    assumption_id: int | None = None
    signal_id: int
    impact: ThesisImpactType
    impact_weight: ImpactWeight
    graph_distance: GraphDistance = GraphDistance.UNCLEAR
    reason: str | None = None
    confidence_level: ConfidenceLevel | None = None


class ThesisImpactMappingResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    impact: ThesisImpactType
    impact_weight: ImpactWeight
    reason: str = Field(min_length=1)
    confidence_level: ConfidenceLevel


# The decomposition's output (week-10.md §2.2). One model is the tool schema the
# model fills in, the check before anything is written, and the boundary: there
# is no field for a verdict on the thesis, so the model has nowhere to put one.
# extra="forbid" turns an invented verdict or recommendation field into a
# validation error instead of a silently dropped key.


class DecomposedAssumption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(
        min_length=1,
        description=(
            "One testable assumption from the narrative, as a single sentence "
            "that evidence could support or weaken."
        ),
    )
    # Required but nullable: the model must say "no node" outright, because a
    # missing node leaves candidates to the companies the assumption names and
    # to semantic similarity.
    # A name, not an id: the service matches it exactly and leaves a name it
    # cannot match null, so one stray name never fails the whole decomposition.
    related_node_name: str | None = Field(
        description=(
            "The supply-chain node the assumption is about, written exactly as "
            "listed, or null if none fits."
        ),
    )
    importance: ImpactWeight = Field(
        description=(
            "How much the narrative depends on this assumption: high if the "
            "thesis falls without it."
        ),
    )


class ThesisDecompositionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(
        min_length=1,
        description="A short title for the thesis, close to the user's own wording.",
    )
    # At most six so the user reads every one before confirming; at least one,
    # not three, so a thin narrative is not padded with invented assumptions.
    assumptions: list[DecomposedAssumption] = Field(
        min_length=1,
        max_length=6,
        description="The testable assumptions the narrative rests on, one per item.",
    )


class AssumptionEvidenceState(StrEnum):
    MISSING = "missing_evidence"
    SUPPORTED = "supported_by_current_evidence"
    CHALLENGED = "challenged_by_current_evidence"
    MIXED = "mixed_evidence"
    INCONCLUSIVE = "inconclusive_evidence"
