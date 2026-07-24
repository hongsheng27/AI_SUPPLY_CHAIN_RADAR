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


class AssumptionEvidenceState(StrEnum):
    MISSING = "missing_evidence"
    SUPPORTED = "supported_by_current_evidence"
    CHALLENGED = "challenged_by_current_evidence"
    MIXED = "mixed_evidence"
    INCONCLUSIVE = "inconclusive_evidence"
