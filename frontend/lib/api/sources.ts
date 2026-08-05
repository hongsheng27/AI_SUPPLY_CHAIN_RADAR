import "server-only";

import type {
  BatchExtractSourcesRequest,
  BatchExtractSourcesResponse,
  BatchIndexSourcesRequest,
  BatchIndexSourcesResponse,
  ManualSourceCreateRequest,
  ManualSourceCreateResponse,
  SourceDetailResponse,
  SourceListResponse,
} from "@/lib/api/source-contract";

const API_BASE_URL =
  process.env.API_BASE_URL ?? "http://127.0.0.1:8010";

export async function fetchSources(): Promise<SourceListResponse> {
  const response = await fetch(`${API_BASE_URL}/sources`, {
    headers: {
      Accept: "application/json",
    },
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(
      `Failed to fetch sources: ${response.status} ${response.statusText}`,
    );
  }

  return (await response.json()) as SourceListResponse;
}

export async function fetchSource(
  sourceId: number,
): Promise<SourceDetailResponse | null> {
  const response = await fetch(
    `${API_BASE_URL}/sources/${sourceId}`,
    {
      headers: {
        Accept: "application/json",
      },
      cache: "no-store",
    },
  );

  if (response.status === 404) {
    return null;
  }

  if (!response.ok) {
    throw new Error(
      `Failed to fetch source ${sourceId}: ` +
        `${response.status} ${response.statusText}`,
    );
  }

  return (await response.json()) as SourceDetailResponse;
}

export async function createManualSource(
  payload: ManualSourceCreateRequest,
): Promise<ManualSourceCreateResponse> {
  const response = await fetch(`${API_BASE_URL}/sources`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    throw new Error(
      `Failed to create source: ${response.status} ${response.statusText}`,
    );
  }

  return (await response.json()) as ManualSourceCreateResponse;
}

async function runBatchProviderAction<T>(
  path: "/sources/extract-all" | "/sources/index-all",
  actionName: string,
  payload?: BatchExtractSourcesRequest | BatchIndexSourcesRequest,
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "X-Confirm-Provider-Action": "true",
  };

  if (payload) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers,
    body: payload ? JSON.stringify(payload) : undefined,
  });

  if (!response.ok) {
    throw new Error(
      `Failed to ${actionName}: ${response.status} ${response.statusText}`,
    );
  }

  return (await response.json()) as T;
}

export function extractSources(
  sourceIds: number[],
): Promise<BatchExtractSourcesResponse> {
  return runBatchProviderAction<BatchExtractSourcesResponse>(
    "/sources/extract-all",
    "extract selected sources",
    { source_ids: sourceIds },
  );
}

export function indexSources(
  sourceIds: number[],
): Promise<BatchIndexSourcesResponse> {
  return runBatchProviderAction<BatchIndexSourcesResponse>(
    "/sources/index-all",
    "index selected sources",
    { source_ids: sourceIds },
  );
}
