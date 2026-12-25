"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import type { IndexingFormState } from "@/lib/api/source-contract";
import type { ExtractionFormState } from "@/lib/api/workspace-contract";
import {
  describeApiRequestError,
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
  } catch (error) {
    // A run that started and failed is kept, so the page has a new row to show.
    revalidatePath(`/sources/${sourceId}`);

    return {
      status: "error",
      message: `Extraction failed: ${describeApiRequestError(error)}`,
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
  } catch (error) {
    return {
      status: "error",
      message: `Indexing failed: ${describeApiRequestError(error)}`,
    };
  }

  revalidatePath(`/sources/${sourceId}`);
  redirect(`/sources/${sourceId}`);
}
