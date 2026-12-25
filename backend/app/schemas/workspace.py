from datetime import date, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.app.core.config import (
    EmbeddingProviderName,
    LLMProviderName,
)
from backend.app.schemas.ask import AskResponse
from backend.app.schemas.evaluation import EvaluationResultStatus
from backend.app.schemas.evidence_mapping import EvidenceGap
from backend.app.schemas.extracted_signal import (
    ConfidenceLevel,
    EvidenceDirectness,
    EvidenceLevel,
    Salience,
    Sentiment,
    SignalType,
    TimeHorizon,
)
from backend.app.schemas.source_detail import RunStatus
from backend.app.schemas.source_document import SourceType
from backend.app.schemas.thesis import (
    AssumptionEvidenceState,
    GraphDistance,
    ImpactWeight,
    ThesisImpactType,
    ThesisStatus,
)


class RelationType(StrEnum):
    SUPPLIER_TO = "supplier_to"
    CUSTOMER_OF = "customer_of"
    UPSTREAM_OF = "upstream_of"
    DOWNSTREAM_OF = "downstream_of"
    PEER_OF = "peer_of"
    EXPOSED_TO = "exposed_to"
    DEPENDS_ON = "depends_on"
    BENEFITS_FROM = "benefits_from"
    RISK_FROM = "risk_from"
    RELATED_TO = "related_to"
    UNKNOWN = "unknown"


class GraphDirection(StrEnum):
    INCOMING = "incoming"
    OUTGOING = "outgoing"


class GraphEntityType(StrEnum):
    SUPPLY_CHAIN_NODE = "supply_chain_node"
    COMPANY = "company"


class GraphEdgeType(StrEnum):
    NODE_RELATION = "node_relation"
    COMPANY_EXPOSURE = "company_exposure"


class GraphVisualizationNode(BaseModel):
    id: str
    entity_type: GraphEntityType
    entity_id: int
    label: str
    subtitle: str | None = None
    signal_count: int
    connection_count: int


class GraphVisualizationEdge(BaseModel):
    id: str
    edge_type: GraphEdgeType
    source: str
    target: str
    relation_type: RelationType
    description: str | None = None
    confidence_level: ConfidenceLevel | None = None
    evidence_text: str | None = None
    source_document_id: int | None = None
    schema_warning: str | None = None


class GraphVisualizationStats(BaseModel):
    supply_chain_node_count: int
    company_count: int
    node_relation_count: int
    company_exposure_count: int
    unsourced_edge_count: int


class GraphVisualizationResponse(BaseModel):
    nodes: list[GraphVisualizationNode]
    edges: list[GraphVisualizationEdge]
    stats: GraphVisualizationStats
    boundary_note: str


class TraceableSignalRead(BaseModel):
    id: int
    source_document_id: int
    source_title: str
    source_url: str | None = None
    extraction_run_id: int | None = None
    company_id: int | None = None
    company_name: str | None = None
    node_id: int | None = None
    node_name: str | None = None
    signal_type: SignalType
    sentiment: Sentiment
    summary: str
    confidence_level: ConfidenceLevel | None = None
    evidence_level: EvidenceLevel
    evidence_directness: EvidenceDirectness
    salience: Salience
    time_horizon: TimeHorizon
    evidence_text: str | None = None


class CompanyListItem(BaseModel):
    id: int
    name: str
    name_en: str | None = None
    ticker: str | None = None
    exchange: str | None = None
    industry: str | None = None
    exposure_count: int
    signal_count: int


class CompanyListResponse(BaseModel):
    items: list[CompanyListItem]
    total: int


class CompanyExposureRead(BaseModel):
    id: int
    node_id: int
    node_name: str
    exposure_type: RelationType
    description: str | None = None
    confidence_level: ConfidenceLevel | None = None
    evidence_text: str | None = None
    source_document_id: int | None = None
    schema_warning: str | None = None


class CompanyDetailResponse(BaseModel):
    id: int
    ticker: str | None = None
    exchange: str | None = None
    name: str
    name_en: str | None = None
    country: str | None = None
    industry: str | None = None
    description: str | None = None
    website: str | None = None
    exposures: list[CompanyExposureRead]
    recent_signals: list[TraceableSignalRead]


class NodeListItem(BaseModel):
    id: int
    name: str
    category: str | None = None
    company_count: int
    incoming_relation_count: int
    outgoing_relation_count: int
    signal_count: int


class NodeListResponse(BaseModel):
    items: list[NodeListItem]
    total: int


class NodeRelationRead(BaseModel):
    id: int
    direction: GraphDirection
    from_node_id: int
    from_node_name: str
    to_node_id: int
    to_node_name: str
    relation_type: RelationType
    description: str | None = None
    confidence_level: ConfidenceLevel | None = None
    evidence_text: str | None = None
    source_document_id: int | None = None
    schema_warning: str | None = None


class NodeCompanyRead(BaseModel):
    company_id: int
    company_name: str
    ticker: str | None = None
    exposure_type: RelationType
    description: str | None = None
    confidence_level: ConfidenceLevel | None = None
    evidence_text: str | None = None
    source_document_id: int | None = None
    schema_warning: str | None = None


class NodeDetailResponse(BaseModel):
    id: int
    name: str
    category: str | None = None
    description: str | None = None
    incoming_relations: list[NodeRelationRead]
    outgoing_relations: list[NodeRelationRead]
    related_companies: list[NodeCompanyRead]
    recent_signals: list[TraceableSignalRead]


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: str = Field(min_length=3, max_length=2_000)
    top_k: int = Field(default=5, ge=1, le=10)


class AskActionResponse(BaseModel):
    provider_mode: str
    result: AskResponse


class ProviderCapabilitiesResponse(BaseModel):
    llm_provider: LLMProviderName
    embedding_provider: EmbeddingProviderName
    real_llm_enabled: bool
    real_embedding_enabled: bool


class ExtractSourceResponse(BaseModel):
    source_id: int
    extraction_run_id: int
    status: RunStatus
    persisted_signal_count: int
    rejected_signal_count: int


class EvaluationRunListItem(BaseModel):
    id: int
    prompt_version_id: int | None = None
    prompt_name: str | None = None
    prompt_version: str | None = None
    model_provider: str
    model_name: str
    total_cases: int
    passed_cases: int
    partial_cases: int
    failed_cases: int
    metrics: dict[str, Any] | None = None
    created_at: datetime


class EvaluationRunListResponse(BaseModel):
    items: list[EvaluationRunListItem]
    total: int
    labeled_case_count: int
    limitation_note: str


class EvaluationResultRead(BaseModel):
    id: int
    evaluation_case_id: int
    source_document_id: int | None = None
    source_title: str | None = None
    input_text: str
    expected_company_id: int | None = None
    expected_company_name: str | None = None
    actual_company_id: int | None = None
    actual_company_name: str | None = None
    expected_node_id: int | None = None
    expected_node_name: str | None = None
    actual_node_id: int | None = None
    actual_node_name: str | None = None
    expected_signal_type: SignalType | None = None
    actual_signal_type: SignalType | None = None
    expected_sentiment: Sentiment | None = None
    actual_sentiment: Sentiment | None = None
    expected_evidence_level: EvidenceLevel | None = None
    actual_evidence_level: EvidenceLevel | None = None
    expected_evidence_directness: EvidenceDirectness | None = None
    actual_evidence_directness: EvidenceDirectness | None = None
    expected_salience: Salience | None = None
    actual_salience: Salience | None = None
    result: EvaluationResultStatus
    field_matches: dict[str, bool] | None = None
    notes: str | None = None


class EvaluationRunDetailResponse(EvaluationRunListItem):
    results: list[EvaluationResultRead]
    limitation_note: str


class ThesisListItem(BaseModel):
    id: int
    title: str
    status: ThesisStatus
    assumption_count: int
    missing_evidence_count: int


class ThesisListResponse(BaseModel):
    items: list[ThesisListItem]
    total: int


class ThesisImpactRead(BaseModel):
    id: int
    signal_id: int
    impact: ThesisImpactType
    impact_weight: ImpactWeight
    graph_distance: GraphDistance
    reason: str | None = None
    confidence_level: ConfidenceLevel | None = None
    signal: TraceableSignalRead
    # The strategy that proposed this pair, read back from the runs' ledgers
    # (week-10.md §2.6): agent_v1 when an agent nominated it. None when no
    # run's plan lists it, as for a pair mapped before runs existed.
    found_by: str | None = None


class ThesisAssumptionRead(BaseModel):
    id: int
    description: str
    related_node_id: int | None = None
    related_node_name: str | None = None
    importance: ImpactWeight
    evidence_state: AssumptionEvidenceState
    impacts: list[ThesisImpactRead]
    # Judgments whose signal a later extraction replaced: kept, but left out of
    # evidence_state and impacts.
    superseded_impact_count: int
    # How the latest closed mapping run looked for evidence, when the state has
    # none that points a way (missing or inconclusive) and a run covered it.
    evidence_gap: EvidenceGap | None = None


class ThesisDetailResponse(BaseModel):
    id: int
    title: str
    description: str | None = None
    related_node_id: int | None = None
    related_node_name: str | None = None
    raw_narrative: str | None = None
    status: ThesisStatus
    assumptions: list[ThesisAssumptionRead]
    unassigned_impacts: list[ThesisImpactRead]
    boundary_note: str


class DashboardSourceItem(BaseModel):
    id: int
    title: str
    source_type: SourceType
    url: str | None = None
    signal_count: int
    extraction_run_count: int


class DashboardSummaryResponse(BaseModel):
    source_count: int
    signal_count: int
    company_count: int
    node_count: int
    thesis_count: int
    missing_assumption_count: int
    latest_sources: list[DashboardSourceItem]
    capacity_constraint_signals: list[TraceableSignalRead]
    latest_evaluation_run: EvaluationRunListItem | None = None
    latest_weekly_report_id: int | None = None
    latest_weekly_report_title: str | None = None


class WeeklyReportCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_date: date
    end_date: date

    @model_validator(mode="after")
    def validate_date_range(self) -> "WeeklyReportCreateRequest":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        if (self.end_date - self.start_date).days > 31:
            raise ValueError("report range cannot exceed 31 days")
        return self


class WeeklyReportRead(BaseModel):
    id: int
    title: str
    start_date: date
    end_date: date
    summary: str | None = None
    content: str
    created_at: datetime
    updated_at: datetime


class WeeklyReportListResponse(BaseModel):
    items: list[WeeklyReportRead]
    total: int
