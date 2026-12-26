import type {
  ConfidenceLevel,
  EvidenceDirectness,
  EvidenceLevel,
  Salience,
  Sentiment,
  SignalType,
  SourceListItem,
  SourceType,
  TimeHorizon,
} from "@/lib/api/source-contract";

export type RelationType =
  | "supplier_to"
  | "customer_of"
  | "upstream_of"
  | "downstream_of"
  | "peer_of"
  | "exposed_to"
  | "depends_on"
  | "benefits_from"
  | "risk_from"
  | "related_to"
  | "unknown";

export type TraceableSignal = {
  id: number;
  source_document_id: number;
  source_title: string;
  source_url: string | null;
  extraction_run_id: number | null;
  company_id: number | null;
  company_name: string | null;
  node_id: number | null;
  node_name: string | null;
  signal_type: SignalType;
  sentiment: Sentiment;
  summary: string;
  confidence_level: ConfidenceLevel | null;
  evidence_level: EvidenceLevel;
  evidence_directness: EvidenceDirectness;
  salience: Salience;
  time_horizon: TimeHorizon;
  evidence_text: string | null;
};

export type CompanyListItem = {
  id: number;
  name: string;
  name_en: string | null;
  ticker: string | null;
  exchange: string | null;
  industry: string | null;
  exposure_count: number;
  signal_count: number;
};

export type CompanyListResponse = {
  items: CompanyListItem[];
  total: number;
};

export type CompanyExposure = {
  id: number;
  node_id: number;
  node_name: string;
  exposure_type: RelationType;
  description: string | null;
  confidence_level: ConfidenceLevel | null;
  evidence_text: string | null;
  source_document_id: number | null;
  schema_warning: string | null;
};

export type CompanyDetailResponse = {
  id: number;
  ticker: string | null;
  exchange: string | null;
  name: string;
  name_en: string | null;
  country: string | null;
  industry: string | null;
  description: string | null;
  website: string | null;
  exposures: CompanyExposure[];
  recent_signals: TraceableSignal[];
};

export type NodeListItem = {
  id: number;
  name: string;
  category: string | null;
  company_count: number;
  incoming_relation_count: number;
  outgoing_relation_count: number;
  signal_count: number;
};

export type NodeListResponse = {
  items: NodeListItem[];
  total: number;
};

export type NodeRelation = {
  id: number;
  direction: "incoming" | "outgoing";
  from_node_id: number;
  from_node_name: string;
  to_node_id: number;
  to_node_name: string;
  relation_type: RelationType;
  description: string | null;
  confidence_level: ConfidenceLevel | null;
  evidence_text: string | null;
  source_document_id: number | null;
  schema_warning: string | null;
};

export type NodeCompany = {
  company_id: number;
  company_name: string;
  ticker: string | null;
  exposure_type: RelationType;
  description: string | null;
  confidence_level: ConfidenceLevel | null;
  schema_warning: string | null;
};

export type NodeDetailResponse = {
  id: number;
  name: string;
  category: string | null;
  description: string | null;
  incoming_relations: NodeRelation[];
  outgoing_relations: NodeRelation[];
  related_companies: NodeCompany[];
  recent_signals: TraceableSignal[];
};

export type GraphEntityType = "supply_chain_node" | "company";
export type GraphEdgeType = "node_relation" | "company_exposure";

export type GraphVisualizationNode = {
  id: string;
  entity_type: GraphEntityType;
  entity_id: number;
  label: string;
  subtitle: string | null;
  signal_count: number;
  connection_count: number;
};

export type GraphVisualizationEdge = {
  id: string;
  edge_type: GraphEdgeType;
  source: string;
  target: string;
  relation_type: RelationType;
  description: string | null;
  confidence_level: ConfidenceLevel | null;
  evidence_text: string | null;
  source_document_id: number | null;
  schema_warning: string | null;
};

export type GraphVisualizationResponse = {
  nodes: GraphVisualizationNode[];
  edges: GraphVisualizationEdge[];
  stats: {
    supply_chain_node_count: number;
    company_count: number;
    node_relation_count: number;
    company_exposure_count: number;
    unsourced_edge_count: number;
  };
  boundary_note: string;
};

export type Citation = {
  source_document_id: number;
  chunk_id: number;
  title: string;
  url: string | null;
  excerpt: string;
};

export type GraphContextItem = {
  kind:
    | "detected_company"
    | "exposed_node"
    | "upstream_node"
    | "downstream_node"
    | "related_node"
    | "peer_company";
  name: string;
  relationship: string;
};

export type RetrievedChunk = {
  chunk_id: number;
  source_document_id: number;
  title: string;
  score: number;
  content_preview: string;
};

export type AskResult = {
  question: string;
  answer: string;
  citations: Citation[];
  confidence: ConfidenceLevel;
  missing_information: string[];
  graph_context_used: GraphContextItem[];
  retrieved_chunks: RetrievedChunk[];
  why_this_answer: {
    detected_companies: string[];
    graph_context_used: string[];
    retrieved_sources: string[];
    chunks_used: number[];
  };
};

export type AskActionResponse = {
  provider_mode: string;
  result: AskResult;
};

export type ProviderCapabilities = {
  llm_provider: "mock" | "claude" | "deepinfra";
  embedding_provider: "mock" | "voyage";
  real_llm_enabled: boolean;
  real_embedding_enabled: boolean;
};

export type AskFormState = {
  status: "idle" | "error" | "success";
  message: string;
  response?: AskActionResponse;
};

export type EvaluationResultStatus =
  | "pass"
  | "fail"
  | "partial"
  | "not_evaluated";

export type EvaluationRunListItem = {
  id: number;
  prompt_version_id: number | null;
  prompt_name: string | null;
  prompt_version: string | null;
  model_provider: string;
  model_name: string;
  total_cases: number;
  passed_cases: number;
  partial_cases: number;
  failed_cases: number;
  metrics: Record<string, unknown> | null;
  created_at: string;
};

export type EvaluationRunListResponse = {
  items: EvaluationRunListItem[];
  total: number;
  labeled_case_count: number;
  limitation_note: string;
};

export type EvaluationResultRead = {
  id: number;
  evaluation_case_id: number;
  source_document_id: number | null;
  source_title: string | null;
  input_text: string;
  expected_company_id: number | null;
  expected_company_name: string | null;
  actual_company_id: number | null;
  actual_company_name: string | null;
  expected_node_id: number | null;
  expected_node_name: string | null;
  actual_node_id: number | null;
  actual_node_name: string | null;
  expected_signal_type: SignalType | null;
  actual_signal_type: SignalType | null;
  expected_sentiment: Sentiment | null;
  actual_sentiment: Sentiment | null;
  expected_evidence_level: EvidenceLevel | null;
  actual_evidence_level: EvidenceLevel | null;
  expected_evidence_directness: EvidenceDirectness | null;
  actual_evidence_directness: EvidenceDirectness | null;
  expected_salience: Salience | null;
  actual_salience: Salience | null;
  result: EvaluationResultStatus;
  field_matches: Record<string, boolean> | null;
  notes: string | null;
};

export type EvaluationRunDetailResponse = EvaluationRunListItem & {
  results: EvaluationResultRead[];
  limitation_note: string;
};

export type ThesisStatus = "draft" | "confirmed" | "archived";
export type ImpactWeight = "high" | "medium" | "low" | "unknown";
export type ThesisImpactType =
  | "support"
  | "weaken"
  | "neutral"
  | "unclear";
export type GraphDistance =
  | "direct"
  | "one_hop"
  | "multi_hop"
  | "unclear";
export type EvidenceState =
  | "missing_evidence"
  | "supported_by_current_evidence"
  | "challenged_by_current_evidence"
  | "mixed_evidence"
  | "inconclusive_evidence";

export type ThesisListItem = {
  id: number;
  title: string;
  status: ThesisStatus;
  assumption_count: number;
  missing_evidence_count: number;
};

export type ThesisListResponse = {
  items: ThesisListItem[];
  total: number;
};

export type ThesisImpact = {
  id: number;
  signal_id: number;
  impact: ThesisImpactType;
  impact_weight: ImpactWeight;
  graph_distance: GraphDistance;
  reason: string | null;
  confidence_level: ConfidenceLevel | null;
  signal: TraceableSignal;
  // The strategy that proposed the pair, read back from the runs' ledgers:
  // "agent_v1" when an agent nominated it. Null when no run's plan lists it.
  found_by: string | null;
};

// What one strategy looked at for one assumption in a mapping run.
export type StrategyScan = {
  strategy: string;
  // Hits per channel, before the channels are joined and capped.
  channel_counts: Record<string, number>;
  candidates: number;
  dropped: number;
  judged: number;
  skipped_existing: number;
  failed: number;
};

// How the latest mapping run that closed as a success looked for evidence.
export type EvidenceGap = {
  run_id: number;
  ended_at: string | null;
  scans: StrategyScan[];
};

export type ThesisAssumption = {
  id: number;
  description: string;
  related_node_id: number | null;
  related_node_name: string | null;
  importance: ImpactWeight;
  evidence_state: EvidenceState;
  impacts: ThesisImpact[];
  // Judgments of signals a later extraction replaced: not in impacts.
  superseded_impact_count: number;
  // Only for missing or inconclusive, once a closed run covered it.
  evidence_gap: EvidenceGap | null;
};

export type ThesisDetailResponse = {
  id: number;
  title: string;
  description: string | null;
  related_node_id: number | null;
  related_node_name: string | null;
  raw_narrative: string | null;
  status: ThesisStatus;
  assumptions: ThesisAssumption[];
  unassigned_impacts: ThesisImpact[];
  boundary_note: string;
};

export type DashboardSummaryResponse = {
  source_count: number;
  signal_count: number;
  company_count: number;
  node_count: number;
  thesis_count: number;
  missing_assumption_count: number;
  latest_sources: SourceListItem[];
  capacity_constraint_signals: TraceableSignal[];
  latest_evaluation_run: EvaluationRunListItem | null;
  latest_weekly_report_id: number | null;
  latest_weekly_report_title: string | null;
};

export type WeeklyReport = {
  id: number;
  title: string;
  start_date: string;
  end_date: string;
  summary: string | null;
  content: string;
  created_at: string;
  updated_at: string;
};

export type WeeklyReportListResponse = {
  items: WeeklyReport[];
  total: number;
};

export type ReportFormState = {
  status: "idle" | "error";
  message: string;
};

export type ExtractionFormState = {
  status: "idle" | "error";
  message: string;
};

// The thesis narrative form (week-10.md §2.4). The bounds repeat the API's, so
// the form can say what is wrong before anything is sent.
export const THESIS_NARRATIVE_MIN_LENGTH = 20;
export const THESIS_NARRATIVE_MAX_LENGTH = 5000;

export type ThesisDecomposeResponse = {
  thesis: ThesisDetailResponse;
  unmatched_node_names: string[];
};

export type ThesisNarrativeFormState = {
  status: "idle" | "error" | "decompose_failed";
  message: string;
  // Set when the thesis was created but its decomposition failed: the draft
  // exists, narrative included, so nothing has to be typed again.
  thesisId?: number;
};

// Batch evidence mapping (week-10.md §2.5): one route serves every step of a
// run. Without a run id it opens one; with one it judges the next pairs, and
// the step that judges the last pair closes the run.
export type MapEvidencePhase = "judging" | "agent" | "done";

export type ChangedAssumption = {
  assumption_id: number;
  description: string;
  before: EvidenceState;
  after: EvidenceState;
};

// Round two of a run with the agent phase: planned once round one is judged;
// ran counts the agents that have run, queued the ones still to run.
export type AgentProgress = {
  planned: boolean;
  ran: number;
  queued: number;
};

export type MapEvidenceResponse = {
  run_id: number;
  phase: MapEvidencePhase;
  // Pairs judged so far, out of total; failed pairs count in both.
  done: number;
  total: number;
  failed: number;
  // Null until the run closes; empty when nothing changed.
  changed_assumptions: ChangedAssumption[] | null;
  // Null when the run has no agent phase.
  agent: AgentProgress | null;
};

export type MappingRunStatus =
  | "pending"
  | "running"
  | "success"
  | "failed"
  | "cancelled";

export type MappingRunSummary = {
  id: number;
  status: MappingRunStatus;
  started_at: string | null;
  ended_at: string | null;
  error_message: string | null;
  model: string;
  strategies: Record<string, Record<string, number>>;
  prompt_version_ids: Record<string, number | null>;
  totals: {
    planned: number;
    judged: number;
    skipped_existing: number;
    failed: number;
  };
  changed_count: number | null;
};

export type MappingRunListResponse = {
  items: MappingRunSummary[];
  total: number;
};

export type MapEvidenceStepResult = {
  response: MapEvidenceResponse | null;
  error_message: string | null;
};

export type { SourceType };
