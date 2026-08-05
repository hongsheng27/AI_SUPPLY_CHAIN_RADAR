"use server";

import type {
  ExtractOneSourceActionResult,
  IndexOneSourceActionResult,
} from "@/lib/api/source-contract";
import { extractSources, indexSources } from "@/lib/api/sources";

export async function extractOneSourceAction(
  sourceId: number,
): Promise<ExtractOneSourceActionResult> {
  if (!Number.isSafeInteger(sourceId) || sourceId <= 0) {
    return {
      result: null,
      error_message: "The selected source ID is invalid.",
    };
  }

  try {
    const response = await extractSources([sourceId]);
    const result = response.results[0];

    if (response.results.length !== 1 || result?.source_id !== sourceId) {
      return {
        result: null,
        error_message: "The extraction API returned an unexpected result.",
      };
    }

    return {
      result,
      error_message: null,
    };
  } catch (error) {
    return {
      result: null,
      error_message:
        error instanceof Error
          ? error.message
          : "The extraction request failed before a result was returned.",
    };
  }
}

export async function indexOneSourceAction(
  sourceId: number,
): Promise<IndexOneSourceActionResult> {
  if (!Number.isSafeInteger(sourceId) || sourceId <= 0) {
    return {
      result: null,
      error_message: "The selected source ID is invalid.",
    };
  }

  try {
    const response = await indexSources([sourceId]);
    const result = response.results[0];

    if (response.results.length !== 1 || result?.source_id !== sourceId) {
      return {
        result: null,
        error_message: "The indexing API returned an unexpected result.",
      };
    }

    return {
      result,
      error_message: null,
    };
  } catch (error) {
    return {
      result: null,
      error_message:
        error instanceof Error
          ? error.message
          : "The indexing request failed before a result was returned.",
    };
  }
}
