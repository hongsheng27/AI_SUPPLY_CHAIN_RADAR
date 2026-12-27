"use client";

import Link from "next/link";
import { useActionState, useMemo, useRef, useState } from "react";

import { createBatchSourcesAction } from "@/app/sources/new/actions";
import { plural, sentenceCase } from "@/components/workspace-ui";
import {
  documentLanguages,
  sourceRegions,
  sourceTypes,
  type BatchSourceMetadataDraft,
  type BatchSourceUploadActionState,
  type DocumentLanguage,
  type SourceListItem,
} from "@/lib/api/source-contract";

const MAX_RAW_TEXT_LENGTH = 200_000;
const MAX_BATCH_FILES = 50;
const SUPPORTED_FILE_EXTENSIONS = [".txt", ".md"] as const;

const LANGUAGE_LABEL: Record<DocumentLanguage, string> = {
  zh_tw: "Traditional Chinese",
  zh_cn: "Simplified Chinese",
  en: "English",
  ja: "Japanese",
  other: "Other",
  unknown: "Unknown",
};

type CorpusPreflightItem = {
  fileName: string;
  byteSize: number;
  characterCount: number;
  status: "ready" | "blocked";
  reason: string;
};

// A labelled input of one file's details.
function Detail({
  label,
  className = "",
  children,
}: {
  label: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <label className={`block text-[0.9375rem] font-semibold ${className}`}>
      {label}
      {children}
    </label>
  );
}

type BatchSourceUploadFormProps = {
  existingSources: SourceListItem[];
  existingSourceCheckAvailable: boolean;
};

const initialState: BatchSourceUploadActionState = {
  status: "idle",
  message: "",
  results: [],
};

function titleFromFileName(fileName: string) {
  return fileName.replace(/\.(txt|md)$/i, "").replaceAll("_", " ");
}

function createMetadataDraft(file: File): BatchSourceMetadataDraft {
  return {
    fileName: file.name,
    title: titleFromFileName(file.name),
    sourceName: "定錨產業筆記",
    sourceType: "industry_report",
    url: "",
    publishedAt: "",
    retrievedAt: "",
    language: "zh_tw",
    region: "taiwan",
  };
}

function isSupportedSourceFile(fileName: string) {
  const normalizedName = fileName.toLowerCase();
  return SUPPORTED_FILE_EXTENSIONS.some((extension) =>
    normalizedName.endsWith(extension),
  );
}

function formatByteSize(byteSize: number) {
  if (byteSize < 1024) {
    return `${byteSize} B`;
  }

  return `${(byteSize / 1024).toFixed(1)} KB`;
}

async function inspectSourceFile(
  file: File,
  index: number,
  duplicateFileNames: Set<string>,
): Promise<CorpusPreflightItem> {
  if (index >= MAX_BATCH_FILES) {
    return {
      fileName: file.name,
      byteSize: file.size,
      characterCount: 0,
      status: "blocked",
      reason: `Only the first ${MAX_BATCH_FILES} files can go up at once.`,
    };
  }

  if (!isSupportedSourceFile(file.name)) {
    return {
      fileName: file.name,
      byteSize: file.size,
      characterCount: 0,
      status: "blocked",
      reason: "Only .txt and .md files can be read.",
    };
  }

  if (duplicateFileNames.has(file.name.toLowerCase())) {
    return {
      fileName: file.name,
      byteSize: file.size,
      characterCount: 0,
      status: "blocked",
      reason: "This file name was chosen more than once.",
    };
  }

  if (file.size === 0) {
    return {
      fileName: file.name,
      byteSize: 0,
      characterCount: 0,
      status: "blocked",
      reason: "The file is empty.",
    };
  }

  let rawText: string;
  try {
    rawText = await file.text();
  } catch {
    return {
      fileName: file.name,
      byteSize: file.size,
      characterCount: 0,
      status: "blocked",
      reason: "The browser could not read this file.",
    };
  }

  if (!rawText.trim()) {
    return {
      fileName: file.name,
      byteSize: file.size,
      characterCount: rawText.length,
      status: "blocked",
      reason: "The file has no text in it.",
    };
  }

  if (rawText.length > MAX_RAW_TEXT_LENGTH) {
    return {
      fileName: file.name,
      byteSize: file.size,
      characterCount: rawText.length,
      status: "blocked",
      reason: `The file is longer than ${MAX_RAW_TEXT_LENGTH.toLocaleString("en-US")} characters.`,
    };
  }

  return {
    fileName: file.name,
    byteSize: file.size,
    characterCount: rawText.length,
    status: "ready",
    reason: "Ready.",
  };
}

export function BatchSourceUploadForm({
  existingSources,
  existingSourceCheckAvailable,
}: BatchSourceUploadFormProps) {
  const [state, formAction, pending] = useActionState(
    createBatchSourcesAction,
    initialState,
  );
  const [drafts, setDrafts] = useState<BatchSourceMetadataDraft[]>([]);
  const [readyFiles, setReadyFiles] = useState<File[]>([]);
  const [preflightItems, setPreflightItems] = useState<CorpusPreflightItem[]>([]);
  const [preflightPending, setPreflightPending] = useState(false);
  const preflightRequestId = useRef(0);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [selectionVersion, setSelectionVersion] = useState(0);
  const [submittedSelectionVersion, setSubmittedSelectionVersion] = useState<
    number | null
  >(null);

  const uploadCompleteForCurrentSelection =
    state.status === "success" &&
    submittedSelectionVersion === selectionVersion;
  const actionBelongsToCurrentSelection =
    submittedSelectionVersion !== null &&
    submittedSelectionVersion === selectionVersion;

  const existingSourcesByUrl = useMemo(
    () =>
      new Map(
        existingSources
          .filter((source) => source.url)
          .map((source) => [source.url as string, source]),
      ),
    [existingSources],
  );
  const duplicateDraftUrls = useMemo(() => {
    const counts = new Map<string, number>();
    for (const draft of drafts) {
      const url = draft.url.trim();
      if (url) {
        counts.set(url, (counts.get(url) ?? 0) + 1);
      }
    }

    return new Set(
      [...counts.entries()]
        .filter(([, count]) => count > 1)
        .map(([url]) => url),
    );
  }, [drafts]);
  const readyFileCount = preflightItems.filter(
    (item) => item.status === "ready",
  ).length;
  const blockedFileCount = preflightItems.length - readyFileCount;

  async function handleFilesChange(
    event: React.ChangeEvent<HTMLInputElement>,
  ) {
    const input = event.currentTarget;
    const files = Array.from(event.currentTarget.files ?? []);
    const requestId = preflightRequestId.current + 1;
    preflightRequestId.current = requestId;
    setPreflightPending(true);

    const fileNameCounts = new Map<string, number>();
    for (const file of files) {
      const normalizedName = file.name.toLowerCase();
      fileNameCounts.set(
        normalizedName,
        (fileNameCounts.get(normalizedName) ?? 0) + 1,
      );
    }
    const duplicateFileNames = new Set(
      [...fileNameCounts.entries()]
        .filter(([, count]) => count > 1)
        .map(([fileName]) => fileName),
    );
    const inspectedFiles = await Promise.all(
      files.map(async (file, index) => ({
        file,
        item: await inspectSourceFile(file, index, duplicateFileNames),
      })),
    );

    if (requestId !== preflightRequestId.current) {
      return;
    }

    const readyFiles = inspectedFiles
      .filter(({ item }) => item.status === "ready")
      .map(({ file }) => file);
    const readyTransfer = new DataTransfer();
    for (const file of readyFiles) {
      readyTransfer.items.add(file);
    }
    input.files = readyTransfer.files;

    setPreflightItems(inspectedFiles.map(({ item }) => item));
    setReadyFiles(readyFiles);
    setDrafts(readyFiles.map(createMetadataDraft));
    setSelectionVersion((current) => current + 1);
    setSubmittedSelectionVersion(null);
    setPreflightPending(false);
  }

  function replaceSubmittedFiles(files: File[]) {
    const transfer = new DataTransfer();
    for (const file of files) {
      transfer.items.add(file);
    }

    if (fileInputRef.current) {
      fileInputRef.current.files = transfer.files;
    }
  }

  function removeReadyFile(index: number) {
    const removedFile = readyFiles[index];
    if (!removedFile) {
      return;
    }

    const nextFiles = readyFiles.filter((_, fileIndex) => fileIndex !== index);
    replaceSubmittedFiles(nextFiles);
    setReadyFiles(nextFiles);
    setDrafts((current) =>
      current.filter((_, draftIndex) => draftIndex !== index),
    );
    setPreflightItems((current) =>
      current.filter(
        (item) =>
          !(
            item.status === "ready" && item.fileName === removedFile.name
          ),
      ),
    );
    setSelectionVersion((current) => current + 1);
    setSubmittedSelectionVersion(null);
  }

  function clearSelection() {
    preflightRequestId.current += 1;
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
    setReadyFiles([]);
    setDrafts([]);
    setPreflightItems([]);
    setPreflightPending(false);
    setSelectionVersion((current) => current + 1);
    setSubmittedSelectionVersion(null);
  }

  function updateDraft(
    index: number,
    patch: Partial<BatchSourceMetadataDraft>,
  ) {
    setDrafts((current) =>
      current.map((draft, draftIndex) =>
        draftIndex === index ? { ...draft, ...patch } : draft,
      ),
    );
  }

  return (
    <form
      action={formAction}
      onSubmit={() => setSubmittedSelectionVersion(selectionVersion)}
      className="mt-4 space-y-7"
    >
      <div className="max-w-4xl">
        <label htmlFor="batch-source-files" className="font-semibold">
          Text or Markdown files, up to {MAX_BATCH_FILES}
        </label>
        <input
          ref={fileInputRef}
          id="batch-source-files"
          name="files"
          type="file"
          accept=".txt,.md,text/plain,text/markdown"
          multiple
          required
          onChange={handleFilesChange}
          aria-busy={preflightPending}
          className="field mt-1.5 block file:mr-4 file:rounded-sm file:border-0 file:bg-ink file:px-3 file:py-1 file:font-semibold file:text-white"
        />
      </div>

      {preflightPending ? (
        <p role="status" className="text-muted">
          Looking through the files…
        </p>
      ) : null}

      {preflightItems.length > 0 && !preflightPending ? (
        <section className="max-w-4xl">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="font-bold">
              {plural(readyFileCount, "file")} ready
              {blockedFileCount ? `, ${blockedFileCount} left out` : ""}
            </h3>
            <button
              type="button"
              onClick={clearSelection}
              disabled={pending}
              className="btn"
            >
              Start over
            </button>
          </div>

          {!existingSourceCheckAvailable ? (
            <p className="notice mt-3">
              The stored documents could not be read just now, so an address
              that is already stored shows up only when the files are saved.
            </p>
          ) : null}

          <ul className="mt-3">
            {preflightItems.map((item, index) => (
              <li
                key={`${item.fileName}-${index}`}
                className="grid gap-x-6 border-t border-line py-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]"
              >
                <span className="font-semibold [overflow-wrap:anywhere]">
                  {item.fileName}
                </span>
                <span
                  className={
                    item.status === "ready" ? "text-muted" : "text-against"
                  }
                >
                  {item.reason}
                  {item.status === "ready"
                    ? ` ${plural(item.characterCount, "character")}, ${formatByteSize(item.byteSize)}.`
                    : ""}
                </span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <input type="hidden" name="metadata" value={JSON.stringify(drafts)} />

      {drafts.length > 0 ? (
        <section>
          <h3 className="font-bold">Check the details</h3>
          <p className="max-w-3xl text-muted">
            Publisher, type, language and region are filled in for 定錨 reports.
            Every file needs its own title and dates.
          </p>

          <div className="mt-4">
            {drafts.map((draft, index) => {
              const normalizedUrl = draft.url.trim();
              const duplicateUrl = duplicateDraftUrls.has(normalizedUrl);
              const existingSource = normalizedUrl
                ? existingSourcesByUrl.get(normalizedUrl)
                : undefined;

              return (
                <fieldset
                  key={`${draft.fileName}-${index}`}
                  className="min-w-0 border-t border-ink py-5"
                >
                  <div className="flex items-start justify-between gap-4">
                    <p className="font-bold [overflow-wrap:anywhere]">
                      {draft.fileName}
                    </p>
                    <button
                      type="button"
                      onClick={() => removeReadyFile(index)}
                      disabled={pending}
                      aria-label={`Leave out ${draft.fileName}`}
                      className="link shrink-0 text-[0.9375rem] font-semibold"
                    >
                      Leave out
                    </button>
                  </div>

                  <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                    <Detail label="Title" className="sm:col-span-2">
                      <input
                        value={draft.title}
                        required
                        onChange={(event) =>
                          updateDraft(index, { title: event.target.value })
                        }
                        className="field mt-1"
                      />
                    </Detail>
                    <Detail
                      label="Address of the original (optional)"
                      className="sm:col-span-2"
                    >
                      <input
                        value={draft.url}
                        type="url"
                        placeholder="https://…"
                        onChange={(event) =>
                          updateDraft(index, { url: event.target.value })
                        }
                        className="field mt-1"
                      />
                      {duplicateUrl ? (
                        <span className="mt-1 block text-against">
                          More than one file has this address. Give each its own.
                        </span>
                      ) : existingSource ? (
                        <span className="mt-1 block font-normal text-muted">
                          Already stored as “{existingSource.title}”. Saving
                          keeps that one.
                        </span>
                      ) : null}
                    </Detail>
                    <Detail label="Published">
                      <input
                        value={draft.publishedAt}
                        type="date"
                        required
                        onChange={(event) =>
                          updateDraft(index, { publishedAt: event.target.value })
                        }
                        className="field mt-1"
                      />
                    </Detail>
                    <Detail label="Fetched">
                      <input
                        value={draft.retrievedAt}
                        type="date"
                        required
                        onChange={(event) =>
                          updateDraft(index, { retrievedAt: event.target.value })
                        }
                        className="field mt-1"
                      />
                    </Detail>
                    <Detail label="Publisher">
                      <input
                        value={draft.sourceName}
                        required
                        onChange={(event) =>
                          updateDraft(index, { sourceName: event.target.value })
                        }
                        className="field mt-1"
                      />
                    </Detail>
                    <Detail label="Type">
                      <select
                        value={draft.sourceType}
                        onChange={(event) =>
                          updateDraft(index, {
                            sourceType: event.target
                              .value as BatchSourceMetadataDraft["sourceType"],
                          })
                        }
                        className="field mt-1"
                      >
                        {sourceTypes.map((sourceType) => (
                          <option key={sourceType} value={sourceType}>
                            {sentenceCase(sourceType)}
                          </option>
                        ))}
                      </select>
                    </Detail>
                    <Detail label="Language">
                      <select
                        value={draft.language}
                        onChange={(event) =>
                          updateDraft(index, {
                            language: event.target
                              .value as BatchSourceMetadataDraft["language"],
                          })
                        }
                        className="field mt-1"
                      >
                        {documentLanguages.map((language) => (
                          <option key={language} value={language}>
                            {LANGUAGE_LABEL[language]}
                          </option>
                        ))}
                      </select>
                    </Detail>
                    <Detail label="Region">
                      <select
                        value={draft.region}
                        onChange={(event) =>
                          updateDraft(index, {
                            region: event.target
                              .value as BatchSourceMetadataDraft["region"],
                          })
                        }
                        className="field mt-1"
                      >
                        {sourceRegions.map((region) => (
                          <option key={region} value={region}>
                            {region === "us" ? "US" : sentenceCase(region)}
                          </option>
                        ))}
                      </select>
                    </Detail>
                  </div>
                </fieldset>
              );
            })}
          </div>
        </section>
      ) : null}

      {state.status !== "idle" && actionBelongsToCurrentSelection ? (
        <div role="status">
          <p
            className={`notice ${state.status === "error" ? "notice-against" : ""}`}
          >
            {state.message}
          </p>
          <ul className="mt-3 max-w-4xl">
            {state.results.map((result, index) => (
              <li
                key={`${result.fileName}-${index}`}
                className="grid gap-x-6 border-t border-line py-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]"
              >
                <span className="font-semibold [overflow-wrap:anywhere]">
                  {result.fileName}
                </span>
                {result.sourceId ? (
                  <Link href={`/sources/${result.sourceId}`} className="link">
                    Open the document
                  </Link>
                ) : (
                  <span className="text-against">{result.error}</span>
                )}
              </li>
            ))}
          </ul>
          {state.status === "success" ? null : (
            <button
              type="button"
              onClick={clearSelection}
              disabled={pending}
              className="btn mt-3"
            >
              Choose other files
            </button>
          )}
        </div>
      ) : null}

      <button
        type="submit"
        disabled={
          pending ||
          preflightPending ||
          drafts.length === 0 ||
          duplicateDraftUrls.size > 0 ||
          uploadCompleteForCurrentSelection
        }
        className="btn btn-ink"
      >
        {pending
          ? "Saving…"
          : uploadCompleteForCurrentSelection
            ? "Saved"
            : drafts.length
              ? `Save ${plural(drafts.length, "document")}`
              : "Save the documents"}
      </button>
    </form>
  );
}
