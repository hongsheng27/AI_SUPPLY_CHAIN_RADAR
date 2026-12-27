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
import { plural, providerName } from "@/components/workspace-ui";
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

function describeOutcome(
  phase: ProviderPhase,
  results: { status: string }[],
  verb: string,
) {
  const count = (status: string) =>
    results.filter((result) => result.status === status).length;
  const parts = [
    [count("success"), verb],
    [count("failed"), "failed"],
    [count("skipped"), "skipped because it was done before"],
  ] as const;

  return (
    <p
      role={phase === "failed" ? "alert" : "status"}
      className={`notice mt-4 ${count("failed") ? "notice-against" : ""}`}
    >
      {parts
        .filter(([number]) => number > 0)
        .map(([number, word]) => `${number} ${word}`)
        .join(", ")}
      .
      {count("failed")
        ? " The ones that failed are still selected, so you can try them again."
        : ""}
    </p>
  );
}

function Progress({
  position,
  total,
  seconds,
  source,
}: {
  position: number;
  total: number;
  seconds: number;
  source: SourceListItem;
}) {
  return (
    <div role="status" className="notice mt-4">
      <p className="font-semibold">
        {position} of {total}: {source.title}
        <span className="ml-3 font-normal text-muted">
          {formatElapsedTime(seconds)}
        </span>
      </p>
      <progress
        className="mt-2 block h-1.5 w-full accent-ink"
        max={total}
        value={position - 1}
        aria-label="Documents done"
      />
      <p className="mt-1.5 text-muted">
        Keep this page open: the next document starts when this one is done.
      </p>
    </div>
  );
}

function Results({
  rows,
}: {
  rows: { id: number; title: string; outcome: string; error: string | null }[];
}) {
  if (!rows.length) return null;
  return (
    <ul className="mt-4 border-b border-line">
      {rows.map(({ id, title, outcome, error }) => (
        <li key={id} className="border-t border-line py-2.5">
          <p className="flex flex-wrap justify-between gap-x-6">
            <Link href={`/sources/${id}`} className="link font-semibold">
              {title}
            </Link>
            <span className={error ? "text-against" : "text-muted"}>
              {outcome}
            </span>
          </p>
          {error ? (
            <p className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words text-sm text-against">
              {error}
            </p>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

// The two things the models do with documents, for the ones that are selected.
// It shows itself only when there is a selection or something to report.
export function BatchSourceOperations({
  selectedSources,
  capabilities,
  onBusyChange,
  onProviderActionComplete,
}: {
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
  const failedSourceIds = extractResults
    .filter((result) => result.status === "failed")
    .map((result) => result.source_id);
  const retryingFailedSources =
    failedSourceIds.length > 0 &&
    failedSourceIds.length === selectedSources.length &&
    selectedSources.every((source) => failedSourceIds.includes(source.id));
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

  if (
    !selectedSourceCount &&
    extractPhase === "idle" &&
    indexPhase === "idle"
  ) {
    return null;
  }

  return (
    <section
      aria-label="Work on the selected documents"
      className="wrap mb-8 border-y border-ink bg-paper py-7"
    >
      <h2 className="heading">
        {selectedSourceCount
          ? `${plural(selectedSourceCount, "document")} selected`
          : "Done"}
      </h2>
      <div className="mt-4 grid gap-x-14 gap-y-9 lg:grid-cols-2">
        <form onSubmit={handleExtractionSubmit}>
          <h3 className="font-bold">Find the signals</h3>
          <label className="mt-1.5 flex items-start gap-3">
            <input
              type="checkbox"
              checked={extractConfirmed}
              onChange={(event) => setExtractConfirmed(event.target.checked)}
              required
              disabled={busy || selectedSourceCount === 0}
              className="mt-1 size-4 shrink-0 accent-ink"
            />
            <span>
              Yes, send them to {providerName(capabilities.llm_provider)} and keep what it
              finds. Documents that were read before are skipped.
              {capabilities.real_llm_enabled ? " This costs money." : ""}
            </span>
          </label>
          <button
            type="submit"
            disabled={busy || selectedSourceCount === 0}
            className="btn btn-ink mt-3.5"
          >
            {extracting
              ? "Reading…"
              : retryingFailedSources
                ? "Try again"
                : "Find signals"}
          </button>

          {extracting && currentSource ? (
            <Progress
              position={currentIndex}
              total={batchTotal}
              seconds={elapsedSeconds}
              source={currentSource}
            />
          ) : null}
          {extractPhase !== "idle" && !extracting
            ? describeOutcome(extractPhase, extractResults, "read")
            : null}
          <Results
            rows={extractResults.map((result) => ({
              id: result.source_id,
              title: result.title,
              outcome:
                result.status === "success"
                  ? `${plural(result.persisted_signal_count, "signal")}, ${result.rejected_signal_count} rejected`
                  : result.status,
              error: result.error_message,
            }))}
          />
        </form>

        <form onSubmit={handleIndexSubmit}>
          <h3 className="font-bold">Make them searchable for Ask</h3>
          <label className="mt-1.5 flex items-start gap-3">
            <input
              type="checkbox"
              checked={indexConfirmed}
              onChange={(event) => setIndexConfirmed(event.target.checked)}
              required
              disabled={busy || selectedSourceCount === 0}
              className="mt-1 size-4 shrink-0 accent-ink"
            />
            <span>
              Yes, send their text to {providerName(capabilities.embedding_provider)} and keep
              the result. Passages that are ready are skipped.
            </span>
          </label>
          <button
            type="submit"
            disabled={busy || selectedSourceCount === 0}
            className="btn btn-ink mt-3.5"
          >
            {indexing
              ? "Preparing…"
              : retryingFailedIndexes
                ? "Try again"
                : "Make searchable"}
          </button>

          {indexing && currentIndexSource ? (
            <Progress
              position={currentIndexPosition}
              total={indexBatchTotal}
              seconds={indexElapsedSeconds}
              source={currentIndexSource}
            />
          ) : null}
          {indexPhase !== "idle" && !indexing
            ? describeOutcome(indexPhase, indexResults, "ready")
            : null}
          <Results
            rows={indexResults.map((result) => ({
              id: result.source_id,
              title: result.title,
              outcome:
                result.status === "success"
                  ? `${result.newly_embedded_chunk_count} of ${plural(result.chunk_count, "passage")} new`
                  : result.status,
              error: result.error_message,
            }))}
          />
        </form>
      </div>
    </section>
  );
}
