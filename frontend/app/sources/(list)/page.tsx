import Link from "next/link";

import { SourceCorpusWorkspace } from "@/components/source-corpus-workspace";
import { fetchSources } from "@/lib/api/sources";
import { fetchProviderCapabilities } from "@/lib/api/workspace";

type SourcesPageProps = {
  searchParams: Promise<{
    upload?: string | string[];
    source_id?: string | string[];
  }>;
};

function parseRequestedSourceIds(value: string | string[] | undefined) {
  const values = Array.isArray(value) ? value : value ? [value] : [];

  return new Set(
    values
      .map((sourceId) => Number(sourceId))
      .filter((sourceId) => Number.isSafeInteger(sourceId) && sourceId > 0),
  );
}

export default async function SourcesPage({ searchParams }: SourcesPageProps) {
  const [sources, capabilities] = await Promise.all([
    fetchSources(),
    fetchProviderCapabilities(),
  ]);
  const requestedSearchParams = await searchParams;
  const requestedSourceIds = parseRequestedSourceIds(
    requestedSearchParams.source_id,
  );
  const initialSelectedSourceIds = sources.items
    .filter((source) => requestedSourceIds.has(source.id))
    .map((source) => source.id);
  const showUploadSuccess =
    requestedSearchParams.upload === "success" &&
    initialSelectedSourceIds.length > 0;

  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <header className="flex flex-col gap-5 border-b border-line pb-8 lg:flex-row lg:items-end lg:justify-between">
        <div className="max-w-3xl">
          <div className="flex items-center gap-3">
            <span className="grid size-9 place-items-center rounded-xl border border-line bg-panel font-mono text-[10px] font-semibold tracking-[0.1em] text-muted">
              SRC
            </span>
            <p className="eyebrow">Research / Source truth</p>
          </div>

          <h1 className="mt-5 text-4xl font-semibold tracking-[-0.045em] sm:text-5xl">
            Source workspace
          </h1>

          <p className="mt-4 max-w-2xl text-base leading-7 text-muted">
            Inspect persisted source documents and the AI-derived records that
            remain traceable to them.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div>
            <span className="rounded-full border border-support/25 bg-support/8 px-3 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-support">
              API connected
            </span>
            <span className="ml-3 font-mono text-xs text-muted">
              {sources.total} persisted sources
            </span>
          </div>
          <Link
            href="/sources/new"
            className="inline-flex min-h-10 items-center rounded-xl bg-ink px-4 text-xs font-semibold text-panel transition hover:bg-support focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
          >
            Add source
          </Link>
        </div>
      </header>

      {showUploadSuccess ? (
        <div
          role="status"
          className="mt-8 rounded-2xl border border-support/25 bg-support/8 px-5 py-4 text-sm text-support"
        >
          {initialSelectedSourceIds.length} source
          {initialSelectedSourceIds.length === 1 ? " is" : "s are"} ready and
          selected below. Confirm the provider action when you are ready to
          extract them.
        </div>
      ) : null}

      <SourceCorpusWorkspace
        sources={sources}
        capabilities={capabilities}
        initialSelectedSourceIds={initialSelectedSourceIds}
      />

      <p className="mt-5 text-xs leading-5 text-muted">
        Page load remains read-only. Batch extraction and indexing run only after
        explicit confirmation and return per-source results.
      </p>
    </div>
  );
}
