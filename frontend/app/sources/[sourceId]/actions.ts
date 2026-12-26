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
      message: "There is no such document.",
    };
  }
  try {
    await extractSource(sourceId);
  } catch (error) {
    // A run that started and failed is kept, so the page has a new row to show.
    revalidatePath(`/sources/${sourceId}`);

    return {
      status: "error",
      message: `The document could not be read: ${describeApiRequestError(error)}`,
    };
  }
  revalidatePath(`/sources/${sourceId}`);
  revalidatePath("/sources");
  revalidatePath("/");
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
      message: "There is no such document.",
    };
  }

  try {
    await indexSource(sourceId);
  } catch (error) {
    return {
      status: "error",
      message: `The document could not be made searchable: ${describeApiRequestError(error)}`,
    };
  }

  revalidatePath(`/sources/${sourceId}`);
  redirect(`/sources/${sourceId}`);
}
