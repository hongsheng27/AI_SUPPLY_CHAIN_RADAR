"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  type FormEvent,
  useEffect,
  useRef,
  useState,
} from "react";

import {
  extractOneSourceAction,
  indexOneSourceAction,
} from "@/app/sources/(list)/actions";
import type {
  BatchExtractionResult,
  BatchIndexResult,
  BatchOperationStatus,
  SourceListItem,
} from "@/lib/api/source-contract";
import type { ProviderCapabilities } from "@/lib/api/workspace-contract";

type ProviderPhase = "idle" | "running" | BatchOperationStatus;

function formatElapsedTime(totalSeconds: number) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

function createRequestFailureResult(
  source: SourceListItem,
  errorMessage: string,
): BatchExtractionResult {
  return {
    source_id: source.id,
    title: source.title,
    status: "failed",
    extraction_run_id: null,
    persisted_signal_count: 0,
    rejected_signal_count: 0,
    error_message: errorMessage,
  };
}

function createIndexFailureResult(
  source: SourceListItem,
  errorMessage: string,
): BatchIndexResult {
  return {
    source_id: source.id,
    title: source.title,
    status: "failed",
    chunk_count: 0,
    embedded_chunk_count: 0,
    created_chunk_count: 0,
    newly_embedded_chunk_count: 0,
    embedding_provider: null,
    embedding_model: null,
    error_message: errorMessage,
  };
}

function resultTone(status: BatchOperationStatus | "error") {
  if (status === "success") {
    return "border-support/25 bg-support/8 text-support";
  }

  if (status === "partial") {
    return "border-source/25 bg-source/8 text-ink";
  }

  return "border-weaken/25 bg-weaken/8 text-weaken";
}

export function BatchSourceOperations({
  sourceCount,
  selectedSources,
  capabilities,
  onBusyChange,
  onProviderActionComplete,
}: {
  sourceCount: number;
  selectedSources: SourceListItem[];
  capabilities: ProviderCapabilities;
  onBusyChange: (busy: boolean) => void;
  onProviderActionComplete: (failedSourceIds: number[]) => void;
}) {
  const router = useRouter();
  const [extractPhase, setExtractPhase] = useState<ProviderPhase>("idle");
  const [extractResults, setExtractResults] = useState<
    BatchExtractionResult[]
  >([]);
  const [extractConfirmed, setExtractConfirmed] = useState(false);
  const [currentSource, setCurrentSource] = useState<SourceListItem | null>(
    null,
  );
  const [currentIndex, setCurrentIndex] = useState(0);
  const [batchTotal, setBatchTotal] = useState(0);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [indexPhase, setIndexPhase] = useState<ProviderPhase>("idle");
  const [indexResults, setIndexResults] = useState<BatchIndexResult[]>([]);
  const [indexConfirmed, setIndexConfirmed] = useState(false);
  const [currentIndexSource, setCurrentIndexSource] =
    useState<SourceListItem | null>(null);
  const [currentIndexPosition, setCurrentIndexPosition] = useState(0);
  const [indexBatchTotal, setIndexBatchTotal] = useState(0);
  const [indexElapsedSeconds, setIndexElapsedSeconds] = useState(0);
  const extractionStartedAt = useRef<number | null>(null);
  const extractionInFlight = useRef(false);
  const indexingStartedAt = useRef<number | null>(null);
  const indexingInFlight = useRef(false);
  const extracting = extractPhase === "running";
  const indexing = indexPhase === "running";
  const busy = extracting || indexing;
  const selectedSourceCount = selectedSources.length;
  const succeededCount = extractResults.filter(
    (result) => result.status === "success",
  ).length;
  const failedCount = extractResults.filter(
    (result) => result.status === "failed",
  ).length;
  const skippedCount = extractResults.filter(
    (result) => result.status === "skipped",
  ).length;
  const failedSourceIds = extractResults
    .filter((result) => result.status === "failed")
    .map((result) => result.source_id);
  const retryingFailedSources =
    failedSourceIds.length > 0 &&
    failedSourceIds.length === selectedSources.length &&
    selectedSources.every((source) => failedSourceIds.includes(source.id));
  const indexSucceededCount = indexResults.filter(
    (result) => result.status === "success",
  ).length;
  const indexFailedCount = indexResults.filter(
    (result) => result.status === "failed",
  ).length;
  const indexSkippedCount = indexResults.filter(
    (result) => result.status === "skipped",
  ).length;
  const failedIndexSourceIds = indexResults
    .filter((result) => result.status === "failed")
    .map((result) => result.source_id);
  const retryingFailedIndexes =
    failedIndexSourceIds.length > 0 &&
    failedIndexSourceIds.length === selectedSources.length &&
    selectedSources.every((source) =>
      failedIndexSourceIds.includes(source.id),
    );

  useEffect(() => {
    onBusyChange(busy);
  }, [busy, onBusyChange]);

  useEffect(() => {
    if (!extracting || extractionStartedAt.current === null) {
      return;
    }

    const updateElapsedTime = () => {
      if (extractionStartedAt.current !== null) {
        setElapsedSeconds(
          Math.floor((Date.now() - extractionStartedAt.current) / 1000),
        );
      }
    };
    const intervalId = window.setInterval(updateElapsedTime, 1000);
    updateElapsedTime();

    return () => window.clearInterval(intervalId);
  }, [extracting]);

  useEffect(() => {
    if (!indexing || indexingStartedAt.current === null) {
      return;
    }

    const updateElapsedTime = () => {
      if (indexingStartedAt.current !== null) {
        setIndexElapsedSeconds(
          Math.floor((Date.now() - indexingStartedAt.current) / 1000),
        );
      }
    };
    const intervalId = window.setInterval(updateElapsedTime, 1000);
    updateElapsedTime();

    return () => window.clearInterval(intervalId);
  }, [indexing]);

  async function handleExtractionSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (
      !extractConfirmed ||
      selectedSources.length === 0 ||
      busy ||
      extractionInFlight.current
    ) {
      return;
    }

    const sourcesToProcess = [...selectedSources];
    const completedResults: BatchExtractionResult[] = [];

    setExtractPhase("running");
    setExtractResults([]);
    setBatchTotal(sourcesToProcess.length);
    setCurrentIndex(0);
    setCurrentSource(null);
    setElapsedSeconds(0);
    extractionStartedAt.current = Date.now();
    extractionInFlight.current = true;

    try {
      for (const [index, source] of sourcesToProcess.entries()) {
        setCurrentIndex(index + 1);
        setCurrentSource(source);

        let result: BatchExtractionResult;
        let stopAfterCurrentSource = false;

        try {
          const actionResult = await extractOneSourceAction(source.id);
          if (actionResult.result === null) {
            result = createRequestFailureResult(
              source,
              actionResult.error_message ?? "No extraction result was returned.",
            );
            stopAfterCurrentSource = true;
          } else {
            result = actionResult.result;
          }
        } catch (error) {
          result = createRequestFailureResult(
            source,
            error instanceof Error
              ? error.message
              : "The extraction request failed before a result was returned.",
          );
          stopAfterCurrentSource = true;
        }

        completedResults.push(result);

        if (stopAfterCurrentSource) {
          for (const unattemptedSource of sourcesToProcess.slice(index + 1)) {
            completedResults.push(
              createRequestFailureResult(
                unattemptedSource,
                "Not attempted because the previous request ended without a confirmed result.",
              ),
            );
          }
        }

        setExtractResults([...completedResults]);

        if (stopAfterCurrentSource) {
          break;
        }
      }
    } finally {
      const finalFailedSourceIds = completedResults
        .filter((result) => result.status === "failed")
        .map((result) => result.source_id);
      const completedNonFailures = completedResults.length - finalFailedSourceIds.length;

      setExtractPhase(
        finalFailedSourceIds.length === 0
          ? "success"
          : completedNonFailures === 0
            ? "failed"
            : "partial",
      );
      setCurrentSource(null);
      setExtractConfirmed(false);
      extractionStartedAt.current = null;
      extractionInFlight.current = false;
      onProviderActionComplete(finalFailedSourceIds);
      router.refresh();
    }
  }

  async function handleIndexSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (
      !indexConfirmed ||
      selectedSources.length === 0 ||
      busy ||
      indexingInFlight.current
    ) {
      return;
    }

    const sourcesToProcess = [...selectedSources];
    const completedResults: BatchIndexResult[] = [];

    setIndexPhase("running");
    setIndexResults([]);
    setIndexBatchTotal(sourcesToProcess.length);
    setCurrentIndexPosition(0);
    setCurrentIndexSource(null);
    setIndexElapsedSeconds(0);
    indexingStartedAt.current = Date.now();
    indexingInFlight.current = true;

    try {
      for (const [index, source] of sourcesToProcess.entries()) {
        setCurrentIndexPosition(index + 1);
        setCurrentIndexSource(source);

        let result: BatchIndexResult;

        try {
          const actionResult = await indexOneSourceAction(source.id);
          result =
            actionResult.result === null
              ? createIndexFailureResult(
                  source,
                  actionResult.error_message ??
                    "No indexing result was returned.",
                )
              : actionResult.result;
        } catch (error) {
          result = createIndexFailureResult(
            source,
            error instanceof Error
              ? error.message
              : "The indexing request failed before a result was returned.",
          );
        }

        completedResults.push(result);
        setIndexResults([...completedResults]);
      }
    } finally {
      const finalFailedSourceIds = completedResults
        .filter((result) => result.status === "failed")
        .map((result) => result.source_id);
      const completedNonFailures =
        completedResults.length - finalFailedSourceIds.length;

      setIndexPhase(
        finalFailedSourceIds.length === 0
          ? "success"
          : completedNonFailures === 0
            ? "failed"
            : "partial",
      );
      setCurrentIndexSource(null);
      setIndexConfirmed(false);
      indexingStartedAt.current = null;
      indexingInFlight.current = false;
      onProviderActionComplete(finalFailedSourceIds);
      router.refresh();
    }
  }

  return (
    <section className="mt-8 rounded-3xl border border-line bg-panel p-6 sm:p-7">
      <div className="flex flex-col gap-3 border-b border-line pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Explicit provider actions</p>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.03em]">
            Process the source corpus
          </h2>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">
            The selection below is shared by both actions. Only the action you
            press calls its provider; completed extractions and existing
            embeddings are skipped.
          </p>
        </div>
        <span className="font-mono text-[10px] uppercase tracking-[0.12em] text-muted">
          {selectedSourceCount} of {sourceCount} selected for provider actions
        </span>
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-2">
        <form
          onSubmit={handleExtractionSubmit}
          className="rounded-2xl border border-line p-5"
        >
          <div className="flex items-center justify-between gap-3">
            <div>
              <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
                Batch extraction
              </p>
              <p className="mt-1 text-sm font-semibold">
                LLM · {capabilities.llm_provider}
              </p>
            </div>
            <span className="rounded-full border border-line bg-canvas px-2.5 py-1 font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
              {capabilities.real_llm_enabled ? "real provider" : "mock provider"}
            </span>
          </div>

          <label className="mt-5 flex items-start gap-3 text-xs leading-5 text-muted">
            <input
              type="checkbox"
              checked={extractConfirmed}
              onChange={(event) => setExtractConfirmed(event.target.checked)}
              required
              disabled={busy || selectedSourceCount === 0}
              className="mt-0.5 size-4 accent-ink"
            />
            <span>
              I confirm this batch may call the configured LLM and persist one
              ExtractionRun per processed source.
            </span>
          </label>

          <button
            type="submit"
            disabled={busy || selectedSourceCount === 0}
            className="mt-5 inline-flex min-h-11 w-full items-center justify-center rounded-xl bg-ink px-5 text-sm font-semibold text-panel transition hover:bg-support disabled:cursor-wait disabled:opacity-60"
          >
            {indexing
              ? "Not running · indexing in progress"
              : extracting
              ? `Processing ${currentIndex} of ${batchTotal}…`
              : selectedSourceCount === 0
                ? "Select sources below"
                : retryingFailedSources
                  ? `Retry failed (${selectedSourceCount}) · ${capabilities.llm_provider}`
                  : `Extract selected (${selectedSourceCount}) · ${capabilities.llm_provider}`}
          </button>

          {extracting && currentSource ? (
            <div
              role="status"
              className="mt-4 rounded-xl border border-source/25 bg-source/8 px-4 py-3"
            >
              <div className="flex items-center justify-between gap-3 text-xs font-semibold text-ink">
                <span>
                  Processing {currentIndex} of {batchTotal}
                </span>
                <span className="font-mono text-[10px] text-muted">
                  {formatElapsedTime(elapsedSeconds)} elapsed
                </span>
              </div>
              <p className="mt-2 truncate text-xs text-muted">
                Source #{currentSource.id} · {currentSource.title}
              </p>
              <p className="mt-2 font-mono text-[10px] uppercase tracking-[0.08em] text-muted">
                {extractResults.length} completed · {batchTotal - currentIndex}{" "}
                remaining after this source
              </p>
              <p className="mt-2 text-[11px] leading-4 text-muted">
                Keep this page open. Each source finishes before the next
                provider request begins.
              </p>
            </div>
          ) : null}

          {extractPhase !== "idle" && extractPhase !== "running" ? (
            <p
              role={extractPhase === "failed" ? "alert" : "status"}
              className={`mt-4 rounded-xl border px-4 py-3 text-xs leading-5 ${resultTone(extractPhase)}`}
            >
              Extraction complete: {succeededCount} succeeded, {failedCount}{" "}
              failed, {skippedCount} skipped.
              {failedCount > 0
                ? " Failed sources remain selected below; confirm and press Retry failed to try them again."
                : " The completed selection has been cleared."}
            </p>
          ) : null}
        </form>

        <form
          onSubmit={handleIndexSubmit}
          className="rounded-2xl border border-line p-5"
        >
          <div className="flex items-center justify-between gap-3">
            <div>
              <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
                Batch indexing
              </p>
              <p className="mt-1 text-sm font-semibold">
                Embeddings · {capabilities.embedding_provider}
              </p>
            </div>
            <span className="rounded-full border border-line bg-canvas px-2.5 py-1 font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
              {capabilities.real_embedding_enabled
                ? "real provider"
                : "mock provider"}
            </span>
          </div>

          <label className="mt-5 flex items-start gap-3 text-xs leading-5 text-muted">
            <input
              type="checkbox"
              checked={indexConfirmed}
              onChange={(event) => setIndexConfirmed(event.target.checked)}
              required
              disabled={busy || selectedSourceCount === 0}
              className="mt-0.5 size-4 accent-ink"
            />
            <span>
              I confirm this batch may call the configured embedding provider
              and persist vectors for unindexed chunks.
            </span>
          </label>

          <button
            type="submit"
            disabled={busy || selectedSourceCount === 0}
            className="mt-5 inline-flex min-h-11 w-full items-center justify-center rounded-xl bg-ink px-5 text-sm font-semibold text-panel transition hover:bg-support disabled:cursor-wait disabled:opacity-60"
          >
            {extracting
              ? "Not running · extraction in progress"
              : indexing
                ? `Indexing ${currentIndexPosition} of ${indexBatchTotal}…`
                : selectedSourceCount === 0
                  ? "Select sources below"
                  : retryingFailedIndexes
                    ? `Retry failed (${selectedSourceCount}) · ${capabilities.embedding_provider}`
                    : `Index selected (${selectedSourceCount}) · ${capabilities.embedding_provider}`}
          </button>

          {indexing && currentIndexSource ? (
            <div
              role="status"
              className="mt-4 rounded-xl border border-source/25 bg-source/8 px-4 py-3"
            >
              <div className="flex items-center justify-between gap-3 text-xs font-semibold text-ink">
                <span>
                  Indexing {currentIndexPosition} of {indexBatchTotal}
                </span>
                <span className="font-mono text-[10px] text-muted">
                  {formatElapsedTime(indexElapsedSeconds)} elapsed
                </span>
              </div>
              <p className="mt-2 truncate text-xs text-muted">
                Source #{currentIndexSource.id} · {currentIndexSource.title}
              </p>
              <p className="mt-2 font-mono text-[10px] uppercase tracking-[0.08em] text-muted">
                {indexResults.length} completed ·{" "}
                {indexBatchTotal - currentIndexPosition} remaining after this
                source
              </p>
              <p className="mt-2 text-[11px] leading-4 text-muted">
                Keep this page open. Each source finishes before the next
                indexing request begins.
              </p>
            </div>
          ) : null}

          {indexPhase !== "idle" && indexPhase !== "running" ? (
            <p
              role={indexPhase === "failed" ? "alert" : "status"}
              className={`mt-4 rounded-xl border px-4 py-3 text-xs leading-5 ${resultTone(indexPhase)}`}
            >
              Indexing complete: {indexSucceededCount} succeeded,{" "}
              {indexFailedCount} failed, {indexSkippedCount} skipped.
              {indexFailedCount > 0
                ? " Failed sources remain selected below; confirm and press Retry failed to try them again."
                : " The completed selection has been cleared."}
            </p>
          ) : null}
        </form>
      </div>

      {extractResults.length > 0 ? (
        <div className="mt-6 overflow-x-auto rounded-2xl border border-line">
          <table className="w-full min-w-[780px] divide-y divide-line text-left text-sm">
            <thead className="bg-canvas text-[10px] uppercase tracking-[0.1em] text-muted">
              <tr>
                <th className="px-4 py-3 font-semibold">Extraction source</th>
                <th className="px-4 py-3 font-semibold">Status</th>
                <th className="px-4 py-3 font-semibold">Run</th>
                <th className="px-4 py-3 font-semibold">Signals</th>
                <th className="px-4 py-3 font-semibold">Rejected</th>
                <th className="px-4 py-3 font-semibold">Error</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {extractResults.map((result) => (
                <tr key={result.source_id}>
                  <td className="px-4 py-3">
                    <Link
                      href={`/sources/${result.source_id}`}
                      className="font-semibold text-source underline-offset-4 hover:underline"
                    >
                      {result.title}
                    </Link>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{result.status}</td>
                  <td className="px-4 py-3">{result.extraction_run_id ?? "—"}</td>
                  <td className="px-4 py-3">{result.persisted_signal_count}</td>
                  <td className="px-4 py-3">{result.rejected_signal_count}</td>
                  <td className="max-w-sm px-4 py-3 text-xs text-weaken">
                    {result.error_message ? (
                      <details>
                        <summary className="cursor-pointer font-semibold">
                          View error
                        </summary>
                        <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap break-words font-sans text-[11px] leading-5">
                          {result.error_message}
                        </pre>
                      </details>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {indexResults.length > 0 ? (
        <div className="mt-6 overflow-x-auto rounded-2xl border border-line">
          <table className="w-full min-w-[860px] divide-y divide-line text-left text-sm">
            <thead className="bg-canvas text-[10px] uppercase tracking-[0.1em] text-muted">
              <tr>
                <th className="px-4 py-3 font-semibold">Index source</th>
                <th className="px-4 py-3 font-semibold">Status</th>
                <th className="px-4 py-3 font-semibold">Chunks</th>
                <th className="px-4 py-3 font-semibold">Embedded</th>
                <th className="px-4 py-3 font-semibold">New vectors</th>
                <th className="px-4 py-3 font-semibold">Provider</th>
                <th className="px-4 py-3 font-semibold">Error</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {indexResults.map((result) => (
                <tr key={result.source_id}>
                  <td className="px-4 py-3">
                    <Link
                      href={`/sources/${result.source_id}`}
                      className="font-semibold text-source underline-offset-4 hover:underline"
                    >
                      {result.title}
                    </Link>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{result.status}</td>
                  <td className="px-4 py-3">{result.chunk_count}</td>
                  <td className="px-4 py-3">{result.embedded_chunk_count}</td>
                  <td className="px-4 py-3">
                    {result.newly_embedded_chunk_count}
                  </td>
                  <td className="px-4 py-3 text-xs">
                    {result.embedding_provider ?? "—"}
                  </td>
                  <td className="max-w-xs px-4 py-3 text-xs text-weaken">
                    {result.error_message ? (
                      <details>
                        <summary className="cursor-pointer font-semibold">
                          View error
                        </summary>
                        <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap break-words font-sans text-[11px] leading-5">
                          {result.error_message}
                        </pre>
                      </details>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}
