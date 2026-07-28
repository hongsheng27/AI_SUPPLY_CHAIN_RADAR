import Link from "next/link";

import { fetchSources } from "@/lib/api/sources";

function formatSourceType(value: string) {
  return value.replaceAll("_", " ");
}

export default async function SourcesPage() {
  const sources = await fetchSources();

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

      <section className="mt-8 overflow-hidden rounded-3xl border border-line bg-panel">
        <div className="hidden grid-cols-[minmax(0,1fr)_180px_120px_140px_140px] gap-4 border-b border-line bg-canvas/60 px-6 py-4 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted md:grid">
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
              className="group relative grid cursor-pointer gap-4 px-6 py-5 transition hover:bg-canvas/55 focus-within:bg-canvas/55 md:grid-cols-[minmax(0,1fr)_180px_120px_140px_140px] md:items-center"
            >
              <div className="min-w-0">
                <p className="font-mono text-[10px] uppercase tracking-[0.12em] text-muted">
                  Source #{source.id}
                </p>
                <h2 className="mt-1 truncate text-sm font-semibold">
                  <Link
                    href={`/sources/${source.id}`}
                    className="underline-offset-4 transition after:absolute after:inset-0 after:content-[''] group-hover:text-source group-hover:underline focus-visible:text-source focus-visible:underline focus-visible:outline-none focus-visible:after:-outline-offset-2 focus-visible:after:outline-2 focus-visible:after:outline-source"
                  >
                    {source.title}
                  </Link>
                </h2>
              </div>

              <span className="w-fit rounded-full border border-source/25 bg-source/8 px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.08em] text-source">
                {formatSourceType(source.source_type)}
              </span>

              <p className="text-sm">
                <span className="font-semibold">{source.signal_count}</span>
                <span className="ml-1 text-xs text-muted">signals</span>
              </p>

              <p className="text-sm">
                <span className="font-semibold">
                  {source.extraction_run_count}
                </span>
                <span className="ml-1 text-xs text-muted">runs</span>
              </p>

              {source.url ? (
                <a
                  href={source.url}
                  target="_blank"
                  rel="noreferrer"
                  className="relative z-10 text-xs font-semibold text-source underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-source"
                >
                  Open source ↗
                </a>
              ) : (
                <span className="text-xs text-muted">Local source</span>
              )}
            </article>
          ))}
        </div>
      </section>

      <p className="mt-5 text-xs leading-5 text-muted">
        Page load is read-only. LLM extraction remains available only through a
        future explicit user action.
      </p>
    </div>
  );
}
