import Link from "next/link";
import { notFound } from "next/navigation";

import { ExtractionButton } from "@/components/extraction-button";
import { IndexingButton } from "@/components/indexing-button";
import type {
  SourceExtractionRunRead,
  SourceSignalRead,
} from "@/lib/api/source-contract";
import { fetchSource } from "@/lib/api/sources";
import { fetchProviderCapabilities } from "@/lib/api/workspace";

function formatSourceType(value: string) {
  return value.replaceAll("_", " ");
}

function getSentimentClass(sentiment: string) {
  switch (sentiment) {
    case "positive":
      return "border-support/25 bg-support/8 text-support";
    case "negative":
      return "border-weaken/25 bg-weaken/8 text-weaken";
    case "mixed":
      return "border-missing/25 bg-missing/8 text-missing";
    default:
      return "border-line bg-canvas text-muted";
  }
}

function getRunStatusClass(status: string) {
  switch (status) {
    case "success":
      return "border-support/25 bg-support/8 text-support";
    case "failed":
      return "border-weaken/25 bg-weaken/8 text-weaken";
    case "running":
      return "border-source/25 bg-source/8 text-source";
    case "pending":
      return "border-missing/25 bg-missing/8 text-missing";
    default:
      return "border-line bg-canvas text-muted";
  }
}

function formatStoredTimestamp(value: string) {
  return value.replace("T", " ").replace("Z", " UTC");
}

// Why a source shows no signals. The runs come newest first.
function describeNoSignals(runs: SourceExtractionRunRead[]) {
  const lastExtraction = runs.find((run) => run.status === "success");

  if (!lastExtraction) {
    return "This page will not generate signals automatically. Extraction requires a separate explicit user action.";
  }

  return lastExtraction.model_provider === "MockProvider"
    ? "The last extraction ran on the mock model. The run is recorded, but its signals are made up, so they are not shown."
    : "The last extraction kept no signals from this source.";
}

function SignalEntityPath({
  signal,
}: {
  signal: SourceSignalRead;
}) {
  const companyLabel =
    signal.company_name ??
    signal.extracted_company ??
    "No company specified";
  const nodeLabel =
    signal.node_name ??
    signal.extracted_node ??
    "No node specified";

  const companyMeta = signal.company_id
    ? signal.company_ticker ?? "Linked company"
    : signal.extracted_company
      ? "Extracted · unlinked"
      : "Industry-level signal";
  const nodeMeta = signal.node_id
    ? "Linked supply-chain node"
    : signal.extracted_node
      ? "Extracted · unlinked"
      : "Node not specified";

  return (
    <div className="mt-4 flex flex-col gap-2 border-t border-line pt-4 sm:flex-row sm:flex-wrap sm:items-center sm:gap-2">
      <span className="mr-1 font-mono text-[9px] font-semibold uppercase tracking-[0.14em] text-muted">
        Context
      </span>

      <div className="flex flex-wrap items-center gap-2">
        {signal.company_id ? (
          <Link
            href={`/companies/${signal.company_id}`}
            title={companyMeta}
            className="rounded-full border border-source/20 bg-source/5 px-3 py-1.5 text-xs font-semibold text-ink transition hover:border-source/45 hover:text-source"
          >
            {companyLabel}
            {signal.company_ticker
              ? ` · ${signal.company_ticker}`
              : ""}
          </Link>
        ) : (
          <span
            title={companyMeta}
            className="rounded-full border border-dashed border-line bg-canvas px-3 py-1.5 text-xs font-semibold text-muted"
          >
            {companyLabel}
          </span>
        )}

        <span
          aria-hidden="true"
          className="font-mono text-xs text-muted"
        >
          →
        </span>

        {signal.node_id ? (
          <Link
            href={`/nodes/${signal.node_id}`}
            title={nodeMeta}
            className="rounded-full border border-source/20 bg-source/5 px-3 py-1.5 text-xs font-semibold text-ink transition hover:border-source/45 hover:text-source"
          >
            {nodeLabel}
          </Link>
        ) : (
          <span
            title={nodeMeta}
            className="rounded-full border border-dashed border-line bg-canvas px-3 py-1.5 text-xs font-semibold text-muted"
          >
            {nodeLabel}
          </span>
        )}
      </div>
    </div>
  );
}

export default async function SourceDetailPage(
  props: PageProps<"/sources/[sourceId]">,
) {
  const { sourceId } = await props.params;

  if (!/^[1-9]\d*$/.test(sourceId)) {
    notFound();
  }

  const numericSourceId = Number(sourceId);

  if (!Number.isSafeInteger(numericSourceId)) {
    notFound();
  }

  const [source, capabilities] = await Promise.all([
    fetchSource(numericSourceId),
    fetchProviderCapabilities(),
  ]);

  if (!source) {
    notFound();
  }

  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <Link
        href="/sources"
        className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted transition hover:text-ink"
      >
        ← Back to sources
      </Link>

      <header className="mt-6 overflow-hidden rounded-[28px] border border-line bg-panel shadow-[0_22px_70px_rgba(28,42,35,0.06)]">
        <div className="px-6 py-7 sm:px-8 sm:py-9 lg:px-10">
          <div className="flex flex-wrap items-center gap-3">
            <span className="rounded-full border border-source/25 bg-source/8 px-3 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-source">
              {formatSourceType(source.source_type)}
            </span>

            <span className="font-mono text-[10px] uppercase tracking-[0.12em] text-muted">
              Source #{source.id}
            </span>
          </div>

          <h1 className="mt-5 max-w-4xl text-4xl font-semibold tracking-[-0.045em] sm:text-5xl">
            {source.title}
          </h1>

          <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-2">
            {source.url ? (
              <a
                href={source.url}
                target="_blank"
                rel="noreferrer"
                className="text-sm font-semibold text-source underline-offset-4 hover:underline"
              >
                Open original source ↗
              </a>
            ) : (
              <span className="text-sm text-muted">
                Local source document
              </span>
            )}

            <span className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
              Read-only on page load
            </span>
          </div>
        </div>

        <div className="grid border-t border-line lg:grid-cols-[minmax(0,1fr)_380px]">
          <section className="px-6 py-7 sm:px-8 lg:px-10 lg:py-8">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <p className="eyebrow">Document identity</p>
                <h2 className="mt-2 text-xl font-semibold tracking-[-0.02em]">
                  Source metadata
                </h2>
              </div>
              <span className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                Persisted with source text
              </span>
            </div>

            <dl className="mt-6 grid gap-x-6 gap-y-5 sm:grid-cols-2 xl:grid-cols-3">
              <div className="border-t border-line pt-3">
                <dt className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-muted">
                  Source name
                </dt>
                <dd className="mt-2 text-sm font-semibold text-ink">
                  {source.source_name ?? "Not recorded"}
                </dd>
              </div>

              <div className="border-t border-line pt-3">
                <dt className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-muted">
                  Source type
                </dt>
                <dd className="mt-2 text-sm font-semibold capitalize text-ink">
                  {formatSourceType(source.source_type)}
                </dd>
              </div>

              <div className="border-t border-line pt-3">
                <dt className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-muted">
                  Language
                </dt>
                <dd className="mt-2 font-mono text-xs font-semibold uppercase text-ink">
                  {source.language}
                </dd>
              </div>

              <div className="border-t border-line pt-3">
                <dt className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-muted">
                  Published
                </dt>
                <dd className="mt-2 font-mono text-xs font-semibold text-ink">
                  {source.published_at ?? "Not recorded"}
                </dd>
              </div>

              <div className="border-t border-line pt-3">
                <dt className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-muted">
                  Retrieved
                </dt>
                <dd className="mt-2 font-mono text-xs font-semibold text-ink">
                  {source.retrieved_at ?? "Not recorded"}
                </dd>
              </div>

              <div className="border-t border-line pt-3">
                <dt className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-muted">
                  Region
                </dt>
                <dd className="mt-2 text-sm font-semibold capitalize text-ink">
                  {formatSourceType(source.region)}
                </dd>
              </div>

              <div className="border-t border-line pt-3 sm:col-span-2 xl:col-span-3">
                <dt className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-muted">
                  Source URL
                </dt>
                <dd className="mt-2 min-w-0 break-all font-mono text-xs leading-5 text-ink">
                  {source.url ? (
                    <a
                      href={source.url}
                      target="_blank"
                      rel="noreferrer"
                      className="underline decoration-line underline-offset-4 transition hover:text-source"
                    >
                      {source.url}
                    </a>
                  ) : (
                    "Not recorded"
                  )}
                </dd>
              </div>
            </dl>
          </section>

          <aside className="border-t border-line bg-canvas/45 px-6 py-7 sm:px-8 lg:border-l lg:border-t-0 lg:px-7 lg:py-8">
            <p className="eyebrow">Processing</p>
            <h2 className="mt-2 text-xl font-semibold tracking-[-0.02em]">
              Evidence pipeline
            </h2>

            <dl className="mt-5 grid grid-cols-3 gap-2">
              <div className="rounded-xl border border-line bg-panel px-3 py-3">
                <dt className="font-mono text-[8px] uppercase tracking-[0.1em] text-muted">
                  Signals
                </dt>
                <dd className="mt-1 text-xl font-semibold">
                  {source.signals.length}
                </dd>
              </div>
              <div className="rounded-xl border border-line bg-panel px-3 py-3">
                <dt className="font-mono text-[8px] uppercase tracking-[0.1em] text-muted">
                  Runs
                </dt>
                <dd className="mt-1 text-xl font-semibold">
                  {source.extraction_runs.length}
                </dd>
              </div>
              <div className="rounded-xl border border-line bg-panel px-3 py-3">
                <dt className="font-mono text-[8px] uppercase tracking-[0.1em] text-muted">
                  Characters
                </dt>
                <dd className="mt-1 text-xl font-semibold">
                  {source.raw_text?.length ?? 0}
                </dd>
              </div>
            </dl>

            <div className="mt-5 grid gap-3">
              <div className="rounded-2xl border border-missing/20 bg-missing/7 p-4">
                <ExtractionButton
                  sourceId={source.id}
                  capabilities={capabilities}
                />
              </div>
              <div className="rounded-2xl border border-source/20 bg-source/5 p-4">
                <IndexingButton
                  sourceId={source.id}
                  searchIndex={source.search_index}
                  capabilities={capabilities}
                />
              </div>
            </div>
          </aside>
        </div>
      </header>

      <nav
        aria-label="Source detail sections"
        className="mt-5 flex flex-wrap items-center gap-2"
      >
        <span className="mr-1 font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-muted">
          Jump to
        </span>
        {[
          ["#signals", "Evidence"],
          ["#runs", "Extraction runs"],
          ["#source-text", "Source text"],
        ].map(([href, label]) => (
          <a
            key={href}
            href={href}
            className="rounded-full border border-line bg-panel px-3 py-1.5 text-xs font-semibold text-muted transition hover:border-source/30 hover:text-source"
          >
            {label}
          </a>
        ))}
      </nav>

      <section id="signals" className="mt-10 scroll-mt-24">
        <div className="flex flex-col gap-3 border-b border-line pb-5 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="eyebrow">Evidence records</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-[-0.03em]">
              Extracted signals
            </h2>
          </div>

          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
            {source.signals.length} traceable records
          </p>
        </div>

        <div className="mt-5 space-y-4">
          {source.signals.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-line bg-panel/55 px-6 py-12 text-center">
              <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
                No persisted signals
              </p>
              <h3 className="mt-3 text-xl font-semibold">
                No evidence records are attached to this source.
              </h3>
              <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-muted">
                {describeNoSignals(source.extraction_runs)}
              </p>
            </div>
          ) : (
            source.signals.map((signal) => (
              <article
                key={signal.id}
                className="rounded-3xl border border-line bg-panel p-6"
              >
                <header className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full border border-source/25 bg-source/8 px-3 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-source">
                      {formatSourceType(signal.signal_type)}
                    </span>

                    <span
                      className={`rounded-full border px-3 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.08em] ${getSentimentClass(
                        signal.sentiment,
                      )}`}
                    >
                      {signal.sentiment}
                    </span>
                  </div>

                  <span className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
                    Signal #{signal.id}
                  </span>
                </header>

                <p className="mt-6 font-mono text-[9px] font-semibold uppercase tracking-[0.14em] text-muted">
                  Signal interpretation
                </p>
                <p className="mt-2 max-w-5xl text-xl font-semibold leading-8 tracking-[-0.015em]">
                  {signal.summary}
                </p>

                <div className="mt-5 rounded-2xl border border-source/20 border-l-[3px] border-l-source bg-source/5 px-5 py-5 sm:px-6">
                  <p className="font-mono text-[9px] font-semibold uppercase tracking-[0.14em] text-source">
                    Source evidence · verbatim
                  </p>

                  {signal.evidence_text ? (
                    <blockquote className="mt-3 max-w-5xl text-base leading-7 text-ink">
                      {signal.evidence_text}
                    </blockquote>
                  ) : (
                    <p className="mt-3 text-sm leading-6 text-missing">
                      No evidence excerpt was persisted for this
                      signal.
                    </p>
                  )}
                </div>

                <SignalEntityPath signal={signal} />

                <dl className="mt-4 grid gap-x-6 gap-y-3 rounded-xl bg-canvas/45 px-4 py-3 sm:grid-cols-2 xl:grid-cols-5">
                  <div>
                    <dt className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                      Confidence
                    </dt>
                    <dd className="mt-1 text-xs font-semibold">
                      {signal.confidence_level
                        ? formatSourceType(
                            signal.confidence_level,
                          )
                        : "not recorded"}
                    </dd>
                  </div>

                  <div>
                    <dt className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                      Evidence level
                    </dt>
                    <dd className="mt-1 text-xs font-semibold">
                      {formatSourceType(signal.evidence_level)}
                    </dd>
                  </div>

                  <div>
                    <dt className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                      Directness
                    </dt>
                    <dd className="mt-1 text-xs font-semibold">
                      {formatSourceType(
                        signal.evidence_directness,
                      )}
                    </dd>
                  </div>

                  <div>
                    <dt className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                      Salience
                    </dt>
                    <dd className="mt-1 text-xs font-semibold">
                      {formatSourceType(signal.salience)}
                    </dd>
                  </div>

                  <div>
                    <dt className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                      Time horizon
                    </dt>
                    <dd className="mt-1 text-xs font-semibold">
                      {formatSourceType(signal.time_horizon)}
                    </dd>
                  </div>
                </dl>

                <footer className="mt-5 flex flex-wrap gap-x-5 gap-y-2 border-t border-line pt-4 font-mono text-[10px] uppercase tracking-[0.08em] text-muted">
                  <span>Source #{signal.source_document_id}</span>
                  <span>
                    {signal.extraction_run_id
                      ? `Run #${signal.extraction_run_id}`
                      : "No extraction run"}
                  </span>
                </footer>
              </article>
            ))
          )}
        </div>
      </section>

      <section id="runs" className="mt-10 scroll-mt-24 border-t border-line pt-8">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="eyebrow">Processing history</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-[-0.03em]">
              Extraction runs
            </h2>
          </div>

          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
            {source.extraction_runs.length} persisted runs
          </p>
        </div>

        <div className="mt-5 space-y-4">
          {source.extraction_runs.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-line bg-panel/55 px-6 py-12 text-center">
              <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
                No extraction history
              </p>
              <h3 className="mt-3 text-xl font-semibold">
                This source has no persisted extraction runs.
              </h3>
              <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-muted">
                Viewing this page does not create a run. A future
                extraction must begin with an explicit user action.
              </p>
            </div>
          ) : (
            source.extraction_runs.map((run) => (
              <article
                key={run.id}
                className="rounded-3xl border border-line bg-panel p-6"
              >
                <header className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">
                        Run #{run.id}
                      </span>
                      <span
                        className={`rounded-full border px-3 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.08em] ${getRunStatusClass(
                          run.status,
                        )}`}
                      >
                        {run.status}
                      </span>
                    </div>

                    <h3 className="mt-3 text-lg font-semibold">
                      {run.model_provider}
                      <span className="mx-2 text-muted">/</span>
                      {run.model_name}
                    </h3>
                  </div>

                  <div className="sm:text-right">
                    <p className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                      Persisted timestamp
                    </p>
                    <time
                      dateTime={run.created_at}
                      className="mt-1 block font-mono text-xs text-ink"
                    >
                      {formatStoredTimestamp(run.created_at)}
                    </time>
                  </div>
                </header>

                <dl className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  <div className="rounded-xl border border-line bg-canvas/55 p-3">
                    <dt className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                      Input tokens
                    </dt>
                    <dd className="mt-1 text-xs font-semibold">
                      {run.input_token_count ?? "not recorded"}
                    </dd>
                  </div>

                  <div className="rounded-xl border border-line bg-canvas/55 p-3">
                    <dt className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                      Output tokens
                    </dt>
                    <dd className="mt-1 text-xs font-semibold">
                      {run.output_token_count ?? "not recorded"}
                    </dd>
                  </div>

                  <div className="rounded-xl border border-line bg-canvas/55 p-3">
                    <dt className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                      Prompt version
                    </dt>
                    <dd className="mt-1 text-xs font-semibold">
                      {run.prompt_version_id
                        ? `#${run.prompt_version_id}`
                        : "not recorded"}
                    </dd>
                  </div>

                  <div className="rounded-xl border border-line bg-canvas/55 p-3">
                    <dt className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                      Source document
                    </dt>
                    <dd className="mt-1 text-xs font-semibold">
                      #{run.source_document_id}
                    </dd>
                  </div>
                </dl>

                {run.error_message ? (
                  <div className="mt-5 rounded-2xl border border-weaken/20 bg-weaken/6 p-4">
                    <p className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-weaken">
                      Error message
                    </p>
                    <p className="mt-2 text-sm leading-6 text-weaken">
                      {run.error_message}
                    </p>
                  </div>
                ) : null}
              </article>
            ))
          )}
        </div>
      </section>

      <section id="source-text" className="mt-10 scroll-mt-24 border-t border-line pb-4 pt-8">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="eyebrow">Persisted corpus</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-[-0.03em]">
              Source text
            </h2>
          </div>

          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
            {source.raw_text?.length ?? 0} characters
          </p>
        </div>

        {source.raw_text ? (
          <div className="mt-5 overflow-hidden rounded-3xl border border-line bg-panel">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-canvas/55 px-5 py-4">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">
                Stored raw text
              </span>
              <span className="font-mono text-[9px] uppercase tracking-[0.1em] text-source">
                No AI transformation applied
              </span>
            </div>

            <pre
              aria-label="Persisted source text"
              className="max-h-[520px] overflow-auto whitespace-pre-wrap break-words px-5 py-6 font-mono text-xs leading-6 text-ink sm:px-6"
            >
              {source.raw_text}
            </pre>
          </div>
        ) : (
          <div className="mt-5 rounded-3xl border border-dashed border-line bg-panel/55 px-6 py-12 text-center">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
              Source text unavailable
            </p>
            <h3 className="mt-3 text-xl font-semibold">
              No raw text was persisted for this source.
            </h3>
            <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-muted">
              The interface will not reconstruct or generate missing
              source content.
            </p>
          </div>
        )}

        <p className="mt-4 text-xs leading-5 text-muted">
          Closed-corpus display only. Public distribution requires
          source-specific license and selected-text controls.
        </p>
      </section>
    </div>
  );
}
