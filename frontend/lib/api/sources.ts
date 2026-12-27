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
import { apiRequest, nullableApiRequest } from "@/lib/api/workspace";

export const fetchSources = () =>
  apiRequest<SourceListResponse>("/sources");
export const fetchSource = (sourceId: number) =>
  nullableApiRequest<SourceDetailResponse>(`/sources/${sourceId}`);

export function createManualSource(payload: ManualSourceCreateRequest) {
  return apiRequest<ManualSourceCreateResponse>("/sources", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

function runBatchProviderAction<T>(
  path: "/sources/extract-all" | "/sources/index-all",
  payload: BatchExtractSourcesRequest | BatchIndexSourcesRequest,
) {
  return apiRequest<T>(path, {
    method: "POST",
    headers: { "X-Confirm-Provider-Action": "true" },
    body: JSON.stringify(payload),
  });
}

export function extractSources(
  sourceIds: number[],
): Promise<BatchExtractSourcesResponse> {
  return runBatchProviderAction<BatchExtractSourcesResponse>(
    "/sources/extract-all",
    { source_ids: sourceIds },
  );
}

export function indexSources(
  sourceIds: number[],
): Promise<BatchIndexSourcesResponse> {
  return runBatchProviderAction<BatchIndexSourcesResponse>(
    "/sources/index-all",
    { source_ids: sourceIds },
  );
}
