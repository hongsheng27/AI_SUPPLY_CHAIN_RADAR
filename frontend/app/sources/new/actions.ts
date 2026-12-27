"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import {
  documentLanguages,
  sourceRegions,
  sourceTypes,
  type BatchSourceMetadataDraft,
  type BatchSourceUploadActionState,
  type DocumentLanguage,
  type ManualSourceActionState,
  type ManualSourceField,
  type SourceRegion,
  type SourceType,
  type UploadFileResult,
} from "@/lib/api/source-contract";
import { createManualSource } from "@/lib/api/sources";
import { describeApiRequestError } from "@/lib/api/workspace";

const MAX_RAW_TEXT_LENGTH = 200_000;
const MAX_BATCH_FILES = 50;
const SUPPORTED_FILE_EXTENSIONS = [".txt", ".md"] as const;

function readText(formData: FormData, name: ManualSourceField) {
  const value = formData.get(name);
  return typeof value === "string" ? value.trim() : "";
}

function isSourceType(value: string): value is SourceType {
  return (sourceTypes as readonly string[]).includes(value);
}

function isDocumentLanguage(value: string): value is DocumentLanguage {
  return (documentLanguages as readonly string[]).includes(value);
}

function isSourceRegion(value: string): value is SourceRegion {
  return (sourceRegions as readonly string[]).includes(value);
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

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isSupportedSourceFile(fileName: string) {
  const lowerName = fileName.toLowerCase();
  return SUPPORTED_FILE_EXTENSIONS.some((extension) =>
    lowerName.endsWith(extension),
  );
}

function parseBatchMetadata(value: FormDataEntryValue | null): unknown[] | null {
  if (typeof value !== "string") {
    return null;
  }

  try {
    const parsed: unknown = JSON.parse(value);
    return Array.isArray(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

function parseMetadataDraft(
  value: unknown,
  expectedFileName: string,
): BatchSourceMetadataDraft | null {
  if (!isRecord(value)) {
    return null;
  }

  const {
    fileName,
    title,
    sourceName,
    sourceType,
    url,
    publishedAt,
    retrievedAt,
    language,
    region,
  } = value;

  if (
    typeof fileName !== "string" ||
    fileName !== expectedFileName ||
    typeof title !== "string" ||
    !title.trim() ||
    typeof sourceName !== "string" ||
    !sourceName.trim() ||
    typeof sourceType !== "string" ||
    !isSourceType(sourceType) ||
    typeof url !== "string" ||
    (url.trim() !== "" && validateUrl(url.trim()) === null) ||
    typeof publishedAt !== "string" ||
    !publishedAt ||
    typeof retrievedAt !== "string" ||
    !retrievedAt ||
    typeof language !== "string" ||
    !isDocumentLanguage(language) ||
    typeof region !== "string" ||
    !isSourceRegion(region)
  ) {
    return null;
  }

  return {
    fileName,
    title: title.trim(),
    sourceName: sourceName.trim(),
    sourceType,
    url: url.trim(),
    publishedAt,
    retrievedAt,
    language,
    region,
  };
}

function failedUploadResult(fileName: string, error: string): UploadFileResult {
  return {
    fileName,
    status: "failed",
    sourceId: null,
    error,
  };
}

function summarizeBatchResults(
  results: UploadFileResult[],
): BatchSourceUploadActionState {
  const succeeded = results.filter((result) => result.status !== "failed").length;
  const failed = results.length - succeeded;
  const status =
    failed === 0 ? "success" : succeeded === 0 ? "error" : "partial";

  return {
    status,
    message: `${succeeded} saved, ${failed} failed.`,
    results,
  };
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
    fieldErrors.title = "Enter a title.";
  }

  if (!isSourceType(sourceType)) {
    fieldErrors.source_type = "Choose a type.";
  }

  if (rawUrl && url === null) {
    fieldErrors.url = "Use a full address that starts with http:// or https://.";
  }

  if (!rawText) {
    fieldErrors.raw_text = "Paste the text.";
  } else if (rawText.length > MAX_RAW_TEXT_LENGTH) {
    fieldErrors.raw_text =
      "Keep the text under 200,000 characters.";
  }

  if (Object.keys(fieldErrors).length > 0 || !isSourceType(sourceType)) {
    return {
      status: "error",
      message: "Check the fields marked below and try again.",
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
  } catch (error) {
    return {
      status: "error",
      message: `The document could not be saved: ${describeApiRequestError(error)}`,
    };
  }

  revalidatePath("/sources");
  revalidatePath("/");
  redirect(`/sources/${result.source.id}`);
}

export async function createBatchSourcesAction(
  _previousState: BatchSourceUploadActionState,
  formData: FormData,
): Promise<BatchSourceUploadActionState> {
  const fileEntries = formData.getAll("files");

  if (fileEntries.length === 0) {
    return {
      status: "error",
      message: "Select at least one .txt or .md file.",
      results: [],
    };
  }

  if (fileEntries.length > MAX_BATCH_FILES) {
    return {
      status: "error",
      message: `Select no more than ${MAX_BATCH_FILES} files per batch.`,
      results: [],
    };
  }

  const metadataEntries = parseBatchMetadata(formData.get("metadata"));

  if (metadataEntries === null) {
    return {
      status: "error",
      message: "The details of the files did not arrive. Choose the files again.",
      results: [],
    };
  }

  if (metadataEntries.length !== fileEntries.length) {
    return {
      status: "error",
      message: "The files and their details do not match. Choose the files again.",
      results: [],
    };
  }

  const fileNameCounts = new Map<string, number>();
  for (const entry of fileEntries) {
    if (entry instanceof File) {
      const normalizedName = entry.name.toLowerCase();
      fileNameCounts.set(
        normalizedName,
        (fileNameCounts.get(normalizedName) ?? 0) + 1,
      );
    }
  }
  const duplicateFileNames = new Set(
    [...fileNameCounts.entries()]
      .filter(([, count]) => count > 1)
      .map(([fileName]) => fileName),
  );

  const urlCounts = new Map<string, number>();
  for (const metadataEntry of metadataEntries) {
    if (!isRecord(metadataEntry) || typeof metadataEntry.url !== "string") {
      continue;
    }

    const url = metadataEntry.url.trim();
    if (url) {
      urlCounts.set(url, (urlCounts.get(url) ?? 0) + 1);
    }
  }
  const duplicateUrls = new Set(
    [...urlCounts.entries()]
      .filter(([, count]) => count > 1)
      .map(([url]) => url),
  );

  const results: UploadFileResult[] = [];

  for (const [index, entry] of fileEntries.entries()) {
    if (!(entry instanceof File)) {
      results.push(failedUploadResult(`file-${index + 1}`, "This is not a file."));
      continue;
    }

    if (!isSupportedSourceFile(entry.name)) {
      results.push(
        failedUploadResult(entry.name, "Only .txt and .md files are supported."),
      );
      continue;
    }

    if (duplicateFileNames.has(entry.name.toLowerCase())) {
      results.push(
        failedUploadResult(
          entry.name,
          "The same file name appears more than once in this batch.",
        ),
      );
      continue;
    }

    const metadata = parseMetadataDraft(metadataEntries[index], entry.name);

    if (metadata === null) {
      results.push(
        failedUploadResult(entry.name, "Some of this file's details are missing or wrong."),
      );
      continue;
    }

    if (duplicateUrls.has(metadata.url)) {
      results.push(
        failedUploadResult(
          entry.name,
          "This address is given to more than one file.",
        ),
      );
      continue;
    }

    const rawText = (await entry.text()).trim();

    if (!rawText) {
      results.push(failedUploadResult(entry.name, "The file is empty."));
      continue;
    }

    if (rawText.length > MAX_RAW_TEXT_LENGTH) {
      results.push(
        failedUploadResult(
          entry.name,
          `The file exceeds ${MAX_RAW_TEXT_LENGTH.toLocaleString()} characters.`,
        ),
      );
      continue;
    }

    try {
      const response = await createManualSource({
        title: metadata.title,
        source_name: metadata.sourceName,
        source_type: metadata.sourceType,
        url: metadata.url || null,
        published_at: metadata.publishedAt,
        retrieved_at: metadata.retrievedAt,
        language: metadata.language,
        region: metadata.region,
        raw_text: rawText,
      });

      results.push({
        fileName: entry.name,
        status: response.created ? "created" : "existing",
        sourceId: response.source.id,
        error: null,
      });
    } catch (error) {
      results.push(
        failedUploadResult(
          entry.name,
          `The document could not be saved: ${describeApiRequestError(error)}`,
        ),
      );
    }
  }

  if (results.some((result) => result.status !== "failed")) {
    revalidatePath("/sources");
    revalidatePath("/");
  }

  const summary = summarizeBatchResults(results);

  if (summary.status === "success") {
    const searchParams = new URLSearchParams({ upload: "success" });

    for (const result of results) {
      if (result.sourceId !== null) {
        searchParams.append("source_id", String(result.sourceId));
      }
    }

    redirect(`/sources?${searchParams.toString()}`);
  }

  return summary;
}
