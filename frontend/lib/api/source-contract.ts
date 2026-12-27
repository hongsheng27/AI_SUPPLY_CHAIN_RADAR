export const sourceTypes = [
    "news",
    "financial_report",
    "earnings_call",
    "investor_presentation",
    "monthly_revenue",
    "industry_report",
    "sec_filing",
    "company_press_release",
    "manual_note",
    "other",
    "unknown",
] as const;

export type SourceType = (typeof sourceTypes)[number];

export const documentLanguages = [
  "zh_tw",
  "zh_cn",
  "en",
  "ja",
  "other",
  "unknown",
] as const;

export type DocumentLanguage = (typeof documentLanguages)[number];

export const sourceRegions = [
  "taiwan",
  "us",
  "china",
  "global",
  "other",
  "unknown",
] as const;

export type SourceRegion = (typeof sourceRegions)[number];

export type SourceListItem = {
    id: number;
    title: string;
    source_type: SourceType;
    url: string | null;
    published_at: string | null;
    signal_count: number;
    extraction_run_count: number;
};

export type SourceListResponse = {
    items: SourceListItem[];
    total: number;
};

export const runStatuses = [
  "pending",
  "running",
  "success",
  "failed",
  "cancelled",
] as const;

export type RunStatus = (typeof runStatuses)[number];

export const signalTypes = [
  "demand_increase",
  "demand_decrease",
  "capacity_expansion",
  "capacity_constraint",
  "inventory_issue",
  "margin_pressure",
  "margin_improvement",
  "customer_order_change",
  "technology_transition",
  "peer_comparison",
  "capex_increase",
  "capex_decrease",
  "revenue_growth",
  "revenue_decline",
  "pricing_power",
  "pricing_pressure",
  "supply_shortage",
  "supply_normalization",
  "unknown",
] as const;

export type SignalType = (typeof signalTypes)[number];

export type Sentiment =
  | "positive"
  | "negative"
  | "neutral"
  | "mixed"
  | "unknown";

export type ConfidenceLevel =
  | "high"
  | "medium"
  | "low"
  | "unknown";

export type EvidenceLevel =
  | "primary"
  | "secondary"
  | "tertiary"
  | "weak"
  | "unknown";

export type EvidenceDirectness =
  | "direct"
  | "indirect"
  | "contextual"
  | "unclear";

export type Salience = "high" | "medium" | "low" | "unknown";

export type TimeHorizon =
  | "short_term"
  | "medium_term"
  | "long_term"
  | "unknown";

export type SourceExtractionRunRead = {
  id: number;
  source_document_id: number;
  prompt_version_id: number | null;
  model_provider: string;
  model_name: string;
  input_token_count: number | null;
  output_token_count: number | null;
  status: RunStatus;
  error_message: string | null;
  created_at: string;
};

export type SearchIndexStatus =
  | "not_indexed"
  | "partial"
  | "indexed";

export type SourceSearchIndexRead = {
  status: SearchIndexStatus;
  chunk_count: number;
  embedded_chunk_count: number;
};

export type IndexSourceResponse = SourceSearchIndexRead & {
  source_id: number;
  created_chunk_count: number;
  newly_embedded_chunk_count: number;
  embedding_provider: string;
  embedding_model: string;
};

export type IndexingFormState = {
  status: "idle" | "error";
  message: string;
};

export type SourceSignalRead = {
  id: number;
  source_document_id: number;
  extraction_run_id: number | null;
  company_id: number | null;
  company_name: string | null;
  company_ticker: string | null;
  extracted_company: string | null;
  node_id: number | null;
  node_name: string | null;
  extracted_node: string | null;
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

export type SourceDetailResponse = {
  id: number;
  title: string;
  source_name: string | null;
  source_type: SourceType;
  url: string | null;
  published_at: string | null;
  retrieved_at: string | null;
  language: DocumentLanguage;
  region: SourceRegion;
  raw_text: string | null;
  search_index: SourceSearchIndexRead;
  extraction_runs: SourceExtractionRunRead[];
  signals: SourceSignalRead[];
};

export type ManualSourceCreateRequest = {
  title: string;
  source_name?: string | null;
  source_type: SourceType;
  url: string | null;
  published_at?: string | null;
  retrieved_at?: string | null;
  language?: DocumentLanguage;
  region?: SourceRegion;
  raw_text: string;
};

export type ManualSourceCreateResponse = {
  created: boolean;
  source: SourceDetailResponse;
};

export type ManualSourceField =
  | "title"
  | "source_type"
  | "url"
  | "raw_text";

export type ManualSourceActionState = {
  status: "idle" | "error";
  message: string;
  fieldErrors?: Partial<Record<ManualSourceField, string>>;
};

export type BatchSourceMetadataDraft = {
  fileName: string;
  title: string;
  sourceName: string;
  sourceType: SourceType;
  url: string;
  publishedAt: string;
  retrievedAt: string;
  language: DocumentLanguage;
  region: SourceRegion;
};

export const uploadFileStatuses = [
  "created",
  "existing",
  "failed",
] as const;

export type UploadFileStatus = (typeof uploadFileStatuses)[number];

export type UploadFileResult = {
  fileName: string;
  status: UploadFileStatus;
  sourceId: number | null;
  error: string | null;
};

export type BatchSourceUploadActionState = {
  status: "idle" | "success" | "partial" | "error";
  message: string;
  results: UploadFileResult[];
};

export type BatchOperationStatus = "success" | "partial" | "failed";

export type BatchExtractionItemStatus =
  | "success"
  | "failed"
  | "skipped";

export type BatchExtractionResult = {
  source_id: number;
  title: string;
  status: BatchExtractionItemStatus;
  extraction_run_id: number | null;
  persisted_signal_count: number;
  rejected_signal_count: number;
  error_message: string | null;
};

export type BatchSourceSelectionRequest = {
  source_ids: number[];
};

export type BatchExtractSourcesRequest = BatchSourceSelectionRequest;

export type BatchIndexSourcesRequest = BatchSourceSelectionRequest;

export type BatchExtractSourcesResponse = {
  status: BatchOperationStatus;
  total: number;
  succeeded: number;
  failed: number;
  skipped: number;
  results: BatchExtractionResult[];
};

export type ExtractOneSourceActionResult = {
  result: BatchExtractionResult | null;
  error_message: string | null;
};

export type IndexOneSourceActionResult = {
  result: BatchIndexResult | null;
  error_message: string | null;
};

export type BatchIndexItemStatus = "success" | "failed" | "skipped";

export type BatchIndexResult = {
  source_id: number;
  title: string;
  status: BatchIndexItemStatus;
  chunk_count: number;
  embedded_chunk_count: number;
  created_chunk_count: number;
  newly_embedded_chunk_count: number;
  embedding_provider: string | null;
  embedding_model: string | null;
  error_message: string | null;
};

export type BatchIndexSourcesResponse = {
  status: BatchOperationStatus;
  total: number;
  succeeded: number;
  failed: number;
  skipped: number;
  results: BatchIndexResult[];
};
