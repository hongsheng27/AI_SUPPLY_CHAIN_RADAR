"use client";

import { useEffect } from "react";

export function WorkspaceError({
  error,
  unstable_retry,
  label,
}: {
  error: Error & { digest?: string };
  unstable_retry: () => void;
  label: string;
}) {
  useEffect(() => {
    console.error(`${label} route failed`, error);
  }, [error, label]);

  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-10 sm:px-8 lg:px-10">
      <div className="rounded-3xl border border-weaken/25 bg-panel p-8">
        <p className="eyebrow">Read API unavailable</p>
        <h1 className="mt-4 text-3xl font-semibold">
          {label} could not be loaded.
        </h1>
        <p className="mt-3 text-sm leading-6 text-muted">
          Confirm FastAPI is running, then retry this read-only request.
          Retrying does not call an LLM.
        </p>
        <button
          type="button"
          onClick={() => unstable_retry()}
          className="mt-6 rounded-xl bg-ink px-5 py-3 text-sm font-semibold text-panel"
        >
          Try again
        </button>
      </div>
    </div>
  );
}
