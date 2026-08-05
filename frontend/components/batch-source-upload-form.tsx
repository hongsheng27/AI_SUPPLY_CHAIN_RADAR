"use client";

import Link from "next/link";
import { useActionState, useMemo, useRef, useState } from "react";

import { createBatchSourcesAction } from "@/app/sources/new/actions";
import {
  documentLanguages,
  sourceRegions,
  sourceTypes,
  type BatchSourceMetadataDraft,
  type BatchSourceUploadActionState,
  type SourceListItem,
} from "@/lib/api/source-contract";

const MAX_RAW_TEXT_LENGTH = 200_000;
const MAX_BATCH_FILES = 50;
const SUPPORTED_FILE_EXTENSIONS = [".txt", ".md"] as const;

type CorpusPreflightItem = {
  fileName: string;
  byteSize: number;
  characterCount: number;
  status: "ready" | "blocked";
  reason: string;
};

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
      reason: `Only the first ${MAX_BATCH_FILES} files can enter one batch.`,
    };
  }

  if (!isSupportedSourceFile(file.name)) {
    return {
      fileName: file.name,
      byteSize: file.size,
      characterCount: 0,
      status: "blocked",
      reason: "Only .txt and .md files are supported.",
    };
  }

  if (duplicateFileNames.has(file.name.toLowerCase())) {
    return {
      fileName: file.name,
      byteSize: file.size,
      characterCount: 0,
      status: "blocked",
      reason: "The same file name appears more than once in this selection.",
    };
  }

  if (file.size === 0) {
    return {
      fileName: file.name,
      byteSize: 0,
      characterCount: 0,
      status: "blocked",
      reason: "The file is empty (0 bytes).",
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
      reason: "The file contains only whitespace.",
    };
  }

  if (rawText.length > MAX_RAW_TEXT_LENGTH) {
    return {
      fileName: file.name,
      byteSize: file.size,
      characterCount: rawText.length,
      status: "blocked",
      reason: `The file exceeds ${MAX_RAW_TEXT_LENGTH.toLocaleString()} characters.`,
    };
  }

  return {
    fileName: file.name,
    byteSize: file.size,
    characterCount: rawText.length,
    status: "ready",
    reason: "Ready for metadata review.",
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
      className="space-y-7"
    >
      <div>
        <label
          htmlFor="batch-source-files"
          className="block text-sm font-semibold text-ink"
        >
          Source files
        </label>
        <p className="mt-1 text-xs leading-5 text-muted">
          Select up to 50 plain-text or Markdown reports. This step only saves
          SourceDocument rows; it does not call an AI or embedding provider.
        </p>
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
          className="mt-3 block w-full rounded-xl border border-line bg-panel px-4 py-3 text-sm file:mr-4 file:rounded-lg file:border-0 file:bg-ink file:px-4 file:py-2 file:text-xs file:font-semibold file:text-panel hover:file:bg-support"
        />
      </div>

      {preflightPending ? (
        <div
          role="status"
          className="rounded-2xl border border-line bg-canvas px-4 py-4 text-sm text-muted"
        >
          Inspecting file contents before metadata review…
        </div>
      ) : null}

      {preflightItems.length > 0 && !preflightPending ? (
        <section className="space-y-4 rounded-2xl border border-line bg-canvas p-4 sm:p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
                Corpus preflight
              </p>
              <h3 className="mt-2 text-lg font-semibold text-ink">
                {readyFileCount} ready · {blockedFileCount} blocked
              </h3>
              <p className="mt-1 text-xs leading-5 text-muted">
                Only ready files continue to metadata review and form submission.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <span className="rounded-full border border-line bg-panel px-3 py-1.5 font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
                {preflightItems.length} selected
              </span>
              <button
                type="button"
                onClick={clearSelection}
                disabled={pending}
                className="rounded-full border border-line bg-panel px-3 py-1.5 text-[10px] font-semibold text-muted transition hover:border-weaken/40 hover:text-weaken disabled:cursor-not-allowed disabled:opacity-50"
              >
                Clear selection
              </button>
            </div>
          </div>

          {!existingSourceCheckAvailable ? (
            <p className="rounded-xl border border-source/25 bg-source/8 px-3 py-2 text-xs leading-5 text-ink">
              The source API was unavailable when this page loaded. File checks
              still work, but existing database URLs cannot be identified until
              upload.
            </p>
          ) : null}

          <div className="grid gap-3 md:grid-cols-2">
            {preflightItems.map((item, index) => (
              <article
                key={`${item.fileName}-${index}`}
                className={`min-w-0 rounded-xl border p-3 ${
                  item.status === "ready"
                    ? "border-support/25 bg-support/8"
                    : "border-weaken/25 bg-weaken/8"
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <p className="min-w-0 break-all font-mono text-xs font-semibold text-ink">
                    {item.fileName}
                  </p>
                  <span
                    className={`shrink-0 font-mono text-[9px] font-semibold uppercase tracking-[0.1em] ${
                      item.status === "ready" ? "text-support" : "text-weaken"
                    }`}
                  >
                    {item.status}
                  </span>
                </div>
                <p className="mt-2 font-mono text-[10px] text-muted">
                  {formatByteSize(item.byteSize)} ·{" "}
                  {item.characterCount.toLocaleString()} characters
                </p>
                <p className="mt-2 text-xs leading-5 text-muted">
                  {item.reason}
                </p>
              </article>
            ))}
          </div>
        </section>
      ) : null}

      <input
        type="hidden"
        name="metadata"
        value={JSON.stringify(drafts)}
      />

      {drafts.length > 0 ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h3 className="text-lg font-semibold text-ink">
                Review metadata
              </h3>
              <p className="mt-1 text-xs leading-5 text-muted">
                Defaults are prefilled for 定錨 reports. Confirm every title and
                date, and add a direct source URL when one is available.
              </p>
            </div>
            <span className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
              {drafts.length} file{drafts.length === 1 ? "" : "s"}
            </span>
          </div>

          <div className="space-y-4">
            {drafts.map((draft, index) => {
              const normalizedUrl = draft.url.trim();
              const duplicateUrl = duplicateDraftUrls.has(normalizedUrl);
              const existingSource = normalizedUrl
                ? existingSourcesByUrl.get(normalizedUrl)
                : undefined;

              return (
                <section
                  key={`${draft.fileName}-${index}`}
                  className="rounded-2xl border border-line bg-panel p-4 sm:p-5"
                >
                <div className="flex items-start gap-3 border-b border-line pb-4">
                  <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-canvas font-mono text-[10px] font-semibold text-muted">
                    {index + 1}
                  </span>
                  <div className="min-w-0">
                    <p className="text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">
                      File
                    </p>
                    <p className="mt-1 break-all font-mono text-xs text-ink">
                      {draft.fileName}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => removeReadyFile(index)}
                    disabled={pending}
                    aria-label={`Remove ${draft.fileName} from this batch`}
                    title="Remove from batch"
                    className="ml-auto grid size-8 shrink-0 place-items-center rounded-lg border border-line text-sm text-muted transition hover:border-weaken/40 hover:text-weaken disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    ×
                  </button>
                </div>

                <div className="mt-4 grid min-w-0 gap-4 md:grid-cols-2 xl:grid-cols-12">
                  <label className="min-w-0 text-xs font-semibold text-muted xl:col-span-5">
                    Title
                    <input
                      value={draft.title}
                      required
                      onChange={(event) =>
                        updateDraft(index, { title: event.target.value })
                      }
                      className="mt-2 block w-full min-w-0 rounded-lg border border-line bg-panel px-3 py-2 text-ink outline-none focus:border-source"
                    />
                  </label>

                  <label className="min-w-0 text-xs font-semibold text-muted xl:col-span-7">
                    Source URL <span className="font-normal">(optional)</span>
                    <input
                      value={draft.url}
                      type="url"
                      placeholder="https://…"
                      onChange={(event) =>
                        updateDraft(index, { url: event.target.value })
                      }
                      className="mt-2 block w-full min-w-0 rounded-lg border border-line bg-panel px-3 py-2 text-ink outline-none focus:border-source"
                    />
                    {!normalizedUrl ? (
                      <span className="mt-2 block text-[11px] font-normal leading-4 text-muted">
                        Leave blank when there is no direct page for this source.
                        A shared channel or event homepage should not be reused
                        across different documents.
                      </span>
                    ) : null}
                    {duplicateUrl ? (
                      <span className="mt-2 block text-[11px] font-normal leading-4 text-weaken">
                        This URL is used by more than one file in this batch.
                        Give each independent source its real URL or combine
                        sections from the same source.
                      </span>
                    ) : existingSource ? (
                      <span className="mt-2 block text-[11px] font-normal leading-4 text-source">
                        Existing Source #{existingSource.id}: {existingSource.title}.
                        Upload will reuse that record.
                      </span>
                    ) : null}
                  </label>

                  <label className="min-w-0 text-xs font-semibold text-muted xl:col-span-3">
                    Published
                    <input
                      value={draft.publishedAt}
                      type="date"
                      required
                      onChange={(event) =>
                        updateDraft(index, {
                          publishedAt: event.target.value,
                        })
                      }
                      className="mt-2 block w-full min-w-0 rounded-lg border border-line bg-panel px-3 py-2 text-ink outline-none focus:border-source"
                    />
                  </label>

                  <label className="min-w-0 text-xs font-semibold text-muted xl:col-span-3">
                    Retrieved
                    <input
                      value={draft.retrievedAt}
                      type="date"
                      required
                      onChange={(event) =>
                        updateDraft(index, {
                          retrievedAt: event.target.value,
                        })
                      }
                      className="mt-2 block w-full min-w-0 rounded-lg border border-line bg-panel px-3 py-2 text-ink outline-none focus:border-source"
                    />
                  </label>

                  <label className="min-w-0 text-xs font-semibold text-muted xl:col-span-3">
                    Source
                    <input
                      value={draft.sourceName}
                      required
                      onChange={(event) =>
                        updateDraft(index, {
                          sourceName: event.target.value,
                        })
                      }
                      className="mt-2 block w-full min-w-0 rounded-lg border border-line bg-panel px-3 py-2 text-ink outline-none focus:border-source"
                    />
                  </label>

                  <label className="min-w-0 text-xs font-semibold text-muted xl:col-span-3">
                    Type
                    <select
                      value={draft.sourceType}
                      onChange={(event) =>
                        updateDraft(index, {
                          sourceType: event.target
                            .value as BatchSourceMetadataDraft["sourceType"],
                        })
                      }
                      className="mt-2 block w-full min-w-0 rounded-lg border border-line bg-panel px-3 py-2 text-ink outline-none focus:border-source"
                    >
                      {sourceTypes.map((sourceType) => (
                        <option key={sourceType} value={sourceType}>
                          {sourceType}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="min-w-0 text-xs font-semibold text-muted xl:col-span-6">
                    Language
                    <select
                      value={draft.language}
                      onChange={(event) =>
                        updateDraft(index, {
                          language: event.target
                            .value as BatchSourceMetadataDraft["language"],
                        })
                      }
                      className="mt-2 block w-full min-w-0 rounded-lg border border-line bg-panel px-3 py-2 text-ink outline-none focus:border-source"
                    >
                      {documentLanguages.map((language) => (
                        <option key={language} value={language}>
                          {language}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="min-w-0 text-xs font-semibold text-muted xl:col-span-6">
                    Region
                    <select
                      value={draft.region}
                      onChange={(event) =>
                        updateDraft(index, {
                          region: event.target
                            .value as BatchSourceMetadataDraft["region"],
                        })
                      }
                      className="mt-2 block w-full min-w-0 rounded-lg border border-line bg-panel px-3 py-2 text-ink outline-none focus:border-source"
                    >
                      {sourceRegions.map((region) => (
                        <option key={region} value={region}>
                          {region}
                        </option>
                      ))}
                    </select>
                  </label>
                  </div>
                </section>
              );
            })}
          </div>
        </div>
      ) : null}

      {state.status !== "idle" && actionBelongsToCurrentSelection ? (
        <div
          className={`rounded-xl border px-4 py-3 text-sm ${
            state.status === "success"
              ? "border-support/25 bg-support/8 text-support"
              : state.status === "partial"
                ? "border-source/25 bg-source/8 text-ink"
                : "border-weaken/25 bg-weaken/8 text-weaken"
          }`}
          role="status"
        >
          {state.message}
        </div>
      ) : null}

      {state.results.length > 0 && actionBelongsToCurrentSelection ? (
        <div className="overflow-hidden rounded-2xl border border-line">
          <table className="w-full divide-y divide-line text-left text-sm">
            <thead className="bg-canvas text-[10px] uppercase tracking-[0.1em] text-muted">
              <tr>
                <th className="px-4 py-3 font-semibold">File</th>
                <th className="px-4 py-3 font-semibold">Result</th>
                <th className="px-4 py-3 font-semibold">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line bg-panel">
              {state.results.map((result, index) => (
                <tr key={`${result.fileName}-${index}`}>
                  <td className="px-4 py-3 font-mono text-xs">
                    {result.fileName}
                  </td>
                  <td className="px-4 py-3">{result.status}</td>
                  <td className="px-4 py-3 text-muted">
                    {result.sourceId ? (
                      <Link
                        href={`/sources/${result.sourceId}`}
                        className="font-semibold text-source underline-offset-4 hover:underline"
                      >
                        Open source #{result.sourceId}
                      </Link>
                    ) : (
                      result.error
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {actionBelongsToCurrentSelection &&
      (state.status === "error" || state.status === "partial") ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-canvas px-4 py-3">
          <p className="text-xs leading-5 text-muted">
            Clear the failed selection to start over. This does not delete any
            SourceDocument that was already created by a partially successful
            batch.
          </p>
          <button
            type="button"
            onClick={clearSelection}
            disabled={pending}
            className="rounded-lg border border-line bg-panel px-3 py-2 text-xs font-semibold text-muted transition hover:border-weaken/40 hover:text-weaken disabled:cursor-not-allowed disabled:opacity-50"
          >
            Clear failed batch
          </button>
        </div>
      ) : null}

      <div className="flex flex-col-reverse gap-3 border-t border-line pt-6 sm:flex-row sm:items-center sm:justify-between">
        <p className="max-w-xl text-xs leading-5 text-muted">
          Uploading persists SourceDocument rows only. Extraction and search
          indexing remain separate, explicit provider actions.
        </p>
        <button
          type="submit"
          disabled={
            pending ||
            preflightPending ||
            drafts.length === 0 ||
            duplicateDraftUrls.size > 0 ||
            uploadCompleteForCurrentSelection
          }
          className="inline-flex min-h-11 items-center justify-center rounded-xl bg-ink px-5 text-sm font-semibold text-panel transition hover:bg-support focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink disabled:cursor-not-allowed disabled:opacity-60"
        >
          {pending
            ? "Uploading sources…"
            : uploadCompleteForCurrentSelection
              ? "Sources uploaded"
              : "Upload reviewed sources"}
        </button>
      </div>
    </form>
  );
}
