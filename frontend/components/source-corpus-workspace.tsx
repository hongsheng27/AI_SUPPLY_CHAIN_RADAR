"use client";

import Link from "next/link";
import { useState } from "react";

import { BatchSourceOperations } from "@/components/batch-source-operations";
import type { SourceListResponse } from "@/lib/api/source-contract";
import type { ProviderCapabilities } from "@/lib/api/workspace-contract";

function formatSourceType(value: string) {
  return value.replaceAll("_", " ");
}

export function SourceCorpusWorkspace({
  sources,
  capabilities,
  initialSelectedSourceIds = [],
}: {
  sources: SourceListResponse;
  capabilities: ProviderCapabilities;
  initialSelectedSourceIds?: number[];
}) {
  const [selectedSourceIds, setSelectedSourceIds] = useState<number[]>(
    initialSelectedSourceIds,
  );
  const [providerActionBusy, setProviderActionBusy] = useState(false);
  const allSourceIds = sources.items.map((source) => source.id);
  const selectedSourceIdSet = new Set(selectedSourceIds);
  const selectedSources = sources.items.filter((source) =>
    selectedSourceIdSet.has(source.id),
  );
  const allSelected =
    allSourceIds.length > 0 && selectedSourceIds.length === allSourceIds.length;

  function toggleSource(sourceId: number) {
    if (providerActionBusy) {
      return;
    }

    setSelectedSourceIds((currentSourceIds) =>
      currentSourceIds.includes(sourceId)
        ? currentSourceIds.filter((currentId) => currentId !== sourceId)
        : [...currentSourceIds, sourceId],
    );
  }

  function toggleAllSources() {
    if (providerActionBusy) {
      return;
    }

    setSelectedSourceIds(allSelected ? [] : allSourceIds);
  }

  function handleProviderActionComplete(failedSourceIds: number[]) {
    setSelectedSourceIds(failedSourceIds);
  }

  return (
    <>
      <BatchSourceOperations
        sourceCount={sources.total}
        selectedSources={selectedSources}
        capabilities={capabilities}
        onBusyChange={setProviderActionBusy}
        onProviderActionComplete={handleProviderActionComplete}
      />

      <section className="mt-8 overflow-hidden rounded-3xl border border-line bg-panel">
        {sources.items.length > 0 ? (
          <div className="flex flex-col gap-3 border-b border-line px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm">
              <span className="font-semibold">{selectedSourceIds.length}</span>
              <span className="ml-1 text-xs text-muted">
                of {sources.total} sources selected for provider actions
              </span>
            </p>
            <button
              type="button"
              onClick={toggleAllSources}
              disabled={providerActionBusy}
              className="w-fit rounded-xl border border-line bg-canvas px-3 py-2 text-xs font-semibold transition hover:border-ink/30 hover:text-source focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink disabled:cursor-wait disabled:opacity-50"
            >
              {allSelected ? "Clear selection" : "Select all"}
            </button>
          </div>
        ) : null}

        <div className="hidden grid-cols-[40px_minmax(0,1fr)_140px_80px_110px_90px] gap-4 border-b border-line bg-canvas/60 px-6 py-4 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted md:grid">
          <span>Select</span>
          <span>Source</span>
          <span>Type</span>
          <span>Signals</span>
          <span>Extraction runs</span>
          <span>Reference</span>
        </div>

        <div className="divide-y divide-line">
          {sources.items.length === 0 ? (
            <div className="grid min-h-[320px] place-items-center px-6 py-12 text-center">
              <div className="max-w-md">
                <span className="inline-flex rounded-full border border-line bg-canvas px-3 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">
                  0 persisted sources
                </span>

                <h2 className="mt-5 text-2xl font-semibold tracking-[-0.03em]">
                  No source documents yet.
                </h2>

                <p className="mt-3 text-sm leading-6 text-muted">
                  The API is available, but the source collection is empty. Add
                  a real SourceDocument through the verified ingestion
                  workflow, then reload this workspace.
                </p>

                <p className="mt-5 font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
                  No placeholder documents are shown
                </p>
              </div>
            </div>
          ) : null}

          {sources.items.map((source) => (
            <article
              key={source.id}
              className={`group relative grid cursor-pointer grid-cols-[32px_minmax(0,1fr)] gap-4 px-6 py-5 transition hover:bg-canvas/55 focus-within:bg-canvas/55 md:grid-cols-[40px_minmax(0,1fr)_140px_80px_110px_90px] md:items-center ${
                selectedSourceIdSet.has(source.id) ? "bg-source/5" : ""
              }`}
            >
              <div className="relative z-20 pt-0.5 md:pt-0">
                <input
                  type="checkbox"
                  checked={selectedSourceIdSet.has(source.id)}
                  onChange={() => toggleSource(source.id)}
                  disabled={providerActionBusy}
                  aria-label={`Select source ${source.id}: ${source.title}`}
                  className="size-4 cursor-pointer accent-ink disabled:cursor-wait disabled:opacity-50"
                />
              </div>

              <div className="min-w-0">
                <p className="font-mono text-[10px] uppercase tracking-[0.12em] text-muted">
                  Source #{source.id}
                </p>
                <h2 className="mt-1 text-sm font-semibold">
                  <Link
                    href={`/sources/${source.id}`}
                    className="underline-offset-4 transition after:absolute after:inset-0 after:content-[''] group-hover:text-source group-hover:underline focus-visible:text-source focus-visible:underline focus-visible:outline-none focus-visible:after:-outline-offset-2 focus-visible:after:outline-2 focus-visible:after:outline-source"
                  >
                    {source.title}
                  </Link>
                </h2>
              </div>

              <span className="col-start-2 w-fit rounded-full border border-source/25 bg-source/8 px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.08em] text-source md:col-auto">
                {formatSourceType(source.source_type)}
              </span>

              <p className="col-start-2 text-sm md:col-auto">
                <span className="font-semibold">{source.signal_count}</span>
                <span className="ml-1 text-xs text-muted">signals</span>
              </p>

              <p className="col-start-2 text-sm md:col-auto">
                <span className="font-semibold">
                  {source.extraction_run_count}
                </span>
                <span className="ml-1 text-xs text-muted">
                  {source.extraction_run_count === 1 ? "run" : "runs"}
                </span>
              </p>

              {source.url ? (
                <a
                  href={source.url}
                  target="_blank"
                  rel="noreferrer"
                  className="relative z-10 col-start-2 text-xs font-semibold text-source underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-source md:col-auto"
                >
                  Open source ↗
                </a>
              ) : (
                <span className="col-start-2 text-xs text-muted md:col-auto">
                  Local source
                </span>
              )}
            </article>
          ))}
        </div>
      </section>
    </>
  );
}
