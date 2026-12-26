"use client";

import Link from "next/link";
import { useState } from "react";

import { BatchSourceOperations } from "@/components/batch-source-operations";
import { PencilTally } from "@/components/pencil-canvas";
import { EmptyState, plural, sentenceCase } from "@/components/workspace-ui";
import type { SourceListItem } from "@/lib/api/source-contract";
import type { ProviderCapabilities } from "@/lib/api/workspace-contract";
import { formatDate } from "@/lib/timeline";

const ROW =
  "grid grid-cols-[1.75rem_minmax(0,1fr)] gap-x-3 gap-y-1 md:grid-cols-[1.75rem_9.5rem_minmax(0,1fr)_minmax(0,1fr)] md:items-center md:gap-x-5";

export function SourceCorpusWorkspace({
  sources,
  capabilities,
  initialSelectedSourceIds = [],
}: {
  // Newest first.
  sources: SourceListItem[];
  capabilities: ProviderCapabilities;
  initialSelectedSourceIds?: number[];
}) {
  const [selectedSourceIds, setSelectedSourceIds] = useState<number[]>(
    initialSelectedSourceIds,
  );
  const [providerActionBusy, setProviderActionBusy] = useState(false);
  const selected = new Set(selectedSourceIds);
  const allSelected = sources.length > 0 && selected.size === sources.length;
  const most = Math.max(1, ...sources.map((source) => source.signal_count));

  function toggleSource(sourceId: number) {
    setSelectedSourceIds((current) =>
      current.includes(sourceId)
        ? current.filter((id) => id !== sourceId)
        : [...current, sourceId],
    );
  }

  if (!sources.length) {
    return (
      <EmptyState
        title="No documents yet"
        body="Add one, and the model finds the signals in it."
      >
        <Link href="/sources/new" className="btn btn-ink">
          Add a document
        </Link>
      </EmptyState>
    );
  }

  return (
    <>
      <BatchSourceOperations
        selectedSources={sources.filter(({ id }) => selected.has(id))}
        capabilities={capabilities}
        onBusyChange={setProviderActionBusy}
        onProviderActionComplete={setSelectedSourceIds}
      />

      <div className="wrap pb-14">
        <label
          className={`${ROW} min-h-11 cursor-pointer items-center border-t border-ink text-[0.9375rem] font-bold`}
        >
          <input
            type="checkbox"
            checked={allSelected}
            onChange={() =>
              setSelectedSourceIds(allSelected ? [] : sources.map(({ id }) => id))
            }
            disabled={providerActionBusy}
            aria-label="Select every document"
            className="size-4 accent-ink"
          />
          <span className="max-md:hidden">Date</span>
          <span>Document</span>
          <span className="max-md:hidden">Signals found in it</span>
        </label>
        <ul className="border-b border-line">
          {sources.map((source) => (
            <li
              key={source.id}
              className={`${ROW} relative border-t border-line py-3 hover:bg-paper ${
                selected.has(source.id) ? "bg-paper" : ""
              }`}
            >
              <input
                type="checkbox"
                checked={selected.has(source.id)}
                onChange={() => toggleSource(source.id)}
                disabled={providerActionBusy}
                aria-label={`Select ${source.title}`}
                className="relative z-10 size-4 accent-ink max-md:mt-1"
              />
              <span className="text-[0.9375rem] text-muted max-md:order-3 max-md:col-start-2">
                {formatDate(source.published_at)}
              </span>
              <span>
                {/* The link covers the row, so all of it can be clicked. */}
                <Link
                  href={`/sources/${source.id}`}
                  className="font-semibold leading-snug underline-offset-4 after:absolute after:inset-0 hover:underline"
                >
                  {source.title}
                </Link>
                <span className="block text-sm text-muted">
                  {sentenceCase(source.source_type)}
                </span>
              </span>
              <span className="flex items-center gap-3 max-md:order-4 max-md:col-start-2">
                {source.extraction_run_count ? (
                  <>
                    <span className="w-8 shrink-0 text-right font-bold">
                      {source.signal_count}
                      <span className="sr-only"> signals</span>
                    </span>
                    <PencilTally
                      count={source.signal_count}
                      most={most}
                      seed={source.id * 7}
                      className="h-7 w-full"
                    />
                  </>
                ) : (
                  <span className="text-[0.9375rem] text-muted">
                    Not read by the model yet
                  </span>
                )}
              </span>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-sm text-muted">
          One stroke is one signal. {plural(sources.length, "document")} in all.
        </p>
      </div>
    </>
  );
}
