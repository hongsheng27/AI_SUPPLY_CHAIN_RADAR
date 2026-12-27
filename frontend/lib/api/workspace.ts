import "server-only";

import type { IndexSourceResponse } from "@/lib/api/source-contract";
import type {
  AskActionResponse,
  CompanyDetailResponse,
  CompanyListResponse,
  DashboardSummaryResponse,
  EvaluationRunDetailResponse,
  EvaluationRunListResponse,
  GraphVisualizationResponse,
  MapEvidenceResponse,
  MappingRunListResponse,
  NodeDetailResponse,
  NodeListResponse,
  ProviderCapabilities,
  ThesisDecomposeResponse,
  ThesisDetailResponse,
  ThesisListResponse,
  WeeklyReport,
  WeeklyReportListResponse,
} from "@/lib/api/workspace-contract";

const API_BASE_URL =
  process.env.API_BASE_URL ?? "http://127.0.0.1:8010";

// The API answers a refused or failed request with a reason the user can act on,
// such as a run mode that does not allow the configured model. Every request keeps
// that reason, not only the status line, so an action can show it.
export class ApiRequestError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

// What an action tells the user when its request fails. Node's fetch stops waiting
// after 300 s without an answer, but the API keeps working on the request, so a
// timeout is not the API being unreachable.
export function describeApiRequestError(error: unknown): string {
  if (error instanceof ApiRequestError) {
    return error.message;
  }

  const cause = error instanceof Error ? error.cause : undefined;

  if (
    typeof cause === "object" &&
    cause !== null &&
    "code" in cause &&
    cause.code === "UND_ERR_HEADERS_TIMEOUT"
  ) {
    return "The API did not answer within 5 minutes, so the page stopped waiting. It may still be working: wait a few minutes, reload this page, then try again.";
  }

  return "The API could not be reached.";
}

type ApiErrorBody = {
  detail?: string | { message?: string } | { msg?: string }[];
};

async function readErrorDetail(response: Response): Promise<string> {
  // Null when the body is not JSON: the status line is then all there is.
  const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
  const detail = body?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  // A validation error lists its problems, and the first one says enough. A
  // refusal that names ids puts its reason beside them.
  const reason = Array.isArray(detail) ? detail[0]?.msg : detail?.message;

  return reason ?? `${response.status} ${response.statusText}`;
}

export async function apiRequest<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
    cache: init?.method ? undefined : "no-store",
  });

  if (!response.ok) {
    throw new ApiRequestError(
      response.status,
      await readErrorDetail(response),
    );
  }

  return (await response.json()) as T;
}

// For a page about one record: null when there is no such record.
export async function nullableApiRequest<T>(
  path: string,
): Promise<T | null> {
  try {
    return await apiRequest<T>(path);
  } catch (error) {
    if (error instanceof ApiRequestError && error.status === 404) {
      return null;
    }

    throw error;
  }
}

export const fetchCompanies = () =>
  apiRequest<CompanyListResponse>("/companies");
export const fetchCompany = (id: number) =>
  nullableApiRequest<CompanyDetailResponse>(`/companies/${id}`);
export const fetchNodes = () =>
  apiRequest<NodeListResponse>("/nodes");
export const fetchNode = (id: number) =>
  nullableApiRequest<NodeDetailResponse>(`/nodes/${id}`);
export const fetchGraph = () =>
  apiRequest<GraphVisualizationResponse>("/graph");
export const fetchEvaluationRuns = () =>
  apiRequest<EvaluationRunListResponse>("/evaluation");
export const fetchEvaluationRun = (id: number) =>
  nullableApiRequest<EvaluationRunDetailResponse>(
    `/evaluation/${id}`,
  );
export const fetchTheses = () =>
  apiRequest<ThesisListResponse>("/theses");
export const fetchThesis = (id: number) =>
  nullableApiRequest<ThesisDetailResponse>(`/theses/${id}`);
export const fetchThesisRuns = (id: number) =>
  apiRequest<MappingRunListResponse>(`/theses/${id}/runs`);
export const fetchDashboard = () =>
  apiRequest<DashboardSummaryResponse>("/dashboard");
export const fetchReports = () =>
  apiRequest<WeeklyReportListResponse>("/reports");
export const fetchProviderCapabilities = () =>
  apiRequest<ProviderCapabilities>("/capabilities");
export const fetchReport = (id: number) =>
  nullableApiRequest<WeeklyReport>(`/reports/${id}`);

export function askWithEvidence(question: string) {
  return apiRequest<AskActionResponse>("/ask", {
    method: "POST",
    headers: { "X-Confirm-Provider-Action": "true" },
    body: JSON.stringify({ question, top_k: 5 }),
  });
}

export function extractSource(sourceId: number) {
  return apiRequest<{
    source_id: number;
    extraction_run_id: number;
    status: string;
    persisted_signal_count: number;
    rejected_signal_count: number;
  }>(`/sources/${sourceId}/extract`, {
    method: "POST",
    headers: {
      "X-Confirm-Provider-Action": "true",
    },
  });
}

export function indexSource(sourceId: number) {
  return apiRequest<IndexSourceResponse>(
    `/sources/${sourceId}/index`,
    {
      method: "POST",
      headers: {
        "X-Confirm-Provider-Action": "true",
      },
    },
  );
}

export function generateReport(
  startDate: string,
  endDate: string,
) {
  return apiRequest<WeeklyReport>("/reports", {
    method: "POST",
    body: JSON.stringify({
      start_date: startDate,
      end_date: endDate,
    }),
  });
}

export function createThesis(rawNarrative: string) {
  return apiRequest<ThesisDetailResponse>("/theses", {
    method: "POST",
    body: JSON.stringify({ raw_narrative: rawNarrative }),
  });
}

// Calls the model through the API, so it sends the explicit-action header the
// route requires. This module is server-only: the browser never sends it.
export function decomposeThesis(thesisId: number) {
  return apiRequest<ThesisDecomposeResponse>(
    `/theses/${thesisId}/decompose`,
    {
      method: "POST",
      headers: { "X-Confirm-Provider-Action": "true" },
    },
  );
}

// No model call: confirm only changes the status. Without a title the API keeps
// the one the thesis already has.
export function confirmThesis(thesisId: number, title?: string) {
  return apiRequest<ThesisDetailResponse>(
    `/theses/${thesisId}/confirm`,
    {
      method: "POST",
      body: JSON.stringify(title === undefined ? {} : { title }),
    },
  );
}

// One step of a mapping run. It reaches the judge, and the embedding service
// when it opens a run, so it sends the explicit-action header. Without a run id
// the API opens a run; the number of pairs per step is the API's default.
export function mapThesisEvidence(thesisId: number, runId: number | null) {
  return apiRequest<MapEvidenceResponse>(
    `/theses/${thesisId}/map-evidence`,
    {
      method: "POST",
      headers: { "X-Confirm-Provider-Action": "true" },
      body: JSON.stringify(runId === null ? {} : { run_id: runId }),
    },
  );
}
