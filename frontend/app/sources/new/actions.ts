"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import {
  sourceTypes,
  type ManualSourceActionState,
  type ManualSourceField,
  type SourceType,
} from "@/lib/api/source-contract";
import { createManualSource } from "@/lib/api/sources";

const MAX_RAW_TEXT_LENGTH = 200_000;

function readText(formData: FormData, name: ManualSourceField) {
  const value = formData.get(name);
  return typeof value === "string" ? value.trim() : "";
}

function isSourceType(value: string): value is SourceType {
  return (sourceTypes as readonly string[]).includes(value);
}

function validateUrl(value: string) {
  if (!value) {
    return null;
  }

  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:"
      ? value
      : null;
  } catch {
    return null;
  }
}

export async function createManualSourceAction(
  _previousState: ManualSourceActionState,
  formData: FormData,
): Promise<ManualSourceActionState> {
  const title = readText(formData, "title");
  const sourceType = readText(formData, "source_type");
  const rawText = readText(formData, "raw_text");
  const rawUrl = readText(formData, "url");
  const url = validateUrl(rawUrl);
  const fieldErrors: ManualSourceActionState["fieldErrors"] = {};

  if (!title) {
    fieldErrors.title = "Enter a source title.";
  }

  if (!isSourceType(sourceType)) {
    fieldErrors.source_type = "Choose a valid source type.";
  }

  if (rawUrl && url === null) {
    fieldErrors.url = "Use a complete http:// or https:// URL.";
  }

  if (!rawText) {
    fieldErrors.raw_text = "Paste the source text.";
  } else if (rawText.length > MAX_RAW_TEXT_LENGTH) {
    fieldErrors.raw_text =
      "Keep the source text under 200,000 characters for this form.";
  }

  if (Object.keys(fieldErrors).length > 0 || !isSourceType(sourceType)) {
    return {
      status: "error",
      message: "Check the highlighted fields and try again.",
      fieldErrors,
    };
  }

  let result;

  try {
    result = await createManualSource({
      title,
      source_type: sourceType,
      url,
      raw_text: rawText,
    });
  } catch {
    return {
      status: "error",
      message:
        "The source could not be saved. Confirm the API is running and try again.",
    };
  }

  revalidatePath("/sources");
  redirect(`/sources/${result.source.id}`);
}
