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
    <div className="wrap flex flex-col items-start gap-4 py-12">
      <h1 className="title">{label} could not be loaded.</h1>
      <p className="max-w-xl text-muted">
        Check that the API is running, then try again. Trying again only reads;
        it never calls a model.
      </p>
      <button
        type="button"
        onClick={() => unstable_retry()}
        className="btn btn-ink"
      >
        Try again
      </button>
    </div>
  );
}
