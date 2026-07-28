"use client";

import { useEffect } from "react";

type SourcesErrorProps = {
  error: Error & { digest?: string };
  unstable_retry: () => void;
};

export default function SourcesError({
  error,
  unstable_retry,
}: SourcesErrorProps) {
  useEffect(() => {
    console.error("Sources route failed", error);
  }, [error]);

  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <div className="overflow-hidden rounded-3xl border border-missing/25 bg-panel">
        <div className="grid gap-8 p-7 sm:p-10 lg:grid-cols-[minmax(0,1fr)_280px] lg:items-end">
          <div className="max-w-2xl">
            <span className="inline-flex rounded-full border border-missing/25 bg-missing/8 px-3 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-missing">
              Source API unavailable
            </span>

            <h1 className="mt-6 text-3xl font-semibold tracking-[-0.04em] sm:text-4xl">
              Sources could not be loaded.
            </h1>

            <p className="mt-4 text-sm leading-6 text-muted">
              The source workspace could not reach its read-only data service.
              Check that FastAPI is running, then try this request again.
            </p>
          </div>

          <div className="rounded-2xl border border-line bg-canvas/70 p-5">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
              Recovery
            </p>

            <button
              type="button"
              onClick={() => unstable_retry()}
              className="mt-4 inline-flex min-h-11 w-full items-center justify-center rounded-xl bg-ink px-4 text-sm font-semibold text-white transition hover:bg-ink/88 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
            >
              Try again
            </button>

            <p className="mt-3 text-xs leading-5 text-muted">
              Retry repeats GET /sources only. It does not run extraction or
              call an LLM.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
