"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import type { IndexingFormState } from "@/lib/api/source-contract";
import type { ExtractionFormState } from "@/lib/api/workspace-contract";
import {
  extractSource,
  indexSource,
} from "@/lib/api/workspace";

export async function extractSourceAction(
  sourceId: number,
  previousState: ExtractionFormState,
  _formData: FormData,
): Promise<ExtractionFormState> {
  void previousState;
  void _formData;

  if (!Number.isSafeInteger(sourceId) || sourceId <= 0) {
    return {
      status: "error",
      message: "Invalid SourceDocument ID.",
    };
  }
  try {
    await extractSource(sourceId);
  } catch {
    return {
      status: "error",
      message:
        "Extraction failed. The failed run is preserved in processing history.",
    };
  }
  revalidatePath(`/sources/${sourceId}`);
  revalidatePath("/sources");
  redirect(`/sources/${sourceId}`);
}

export async function indexSourceAction(
  sourceId: number,
  previousState: IndexingFormState,
  _formData: FormData,
): Promise<IndexingFormState> {
  void previousState;
  void _formData;

  if (!Number.isSafeInteger(sourceId) || sourceId <= 0) {
    return {
      status: "error",
      message: "Invalid SourceDocument ID.",
    };
  }

  try {
    await indexSource(sourceId);
  } catch {
    return {
      status: "error",
      message:
        "Indexing failed. No incomplete embedding batch was persisted.",
    };
  }

  revalidatePath(`/sources/${sourceId}`);
  redirect(`/sources/${sourceId}`);
}
