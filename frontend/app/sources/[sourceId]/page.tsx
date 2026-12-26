import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cache } from "react";

import type { DocumentNote } from "@/components/annotated-document";
import { DocumentViews } from "@/components/document-views";
import { ExtractionButton } from "@/components/extraction-button";
import { IndexingButton } from "@/components/indexing-button";
import {
  formatEnum,
  PageHead,
  plural,
  sentenceCase,
} from "@/components/workspace-ui";
import type {
  SourceDetailResponse,
  SourceExtractionRunRead,
  SourceSignalRead,
} from "@/lib/api/source-contract";
import { fetchSource } from "@/lib/api/sources";
import {
  fetchCompanies,
  fetchProviderCapabilities,
  fetchTheses,
  fetchThesis,
} from "@/lib/api/workspace";
import { judgmentQuery, sideOf, withoutPeriod } from "@/lib/judgments";
import { markDocument } from "@/lib/quotes";
import { formatStoredLocal } from "@/lib/stored-time";
import { companyLabel } from "@/lib/supply-chain";
import { formatDate } from "@/lib/timeline";

// The page and its title both need it; one request serves the two.
const readSource = cache(async (sourceId: string) => {
  const id = Number(sourceId);
  if (!/^[1-9]\d*$/.test(sourceId) || !Number.isSafeInteger(id)) notFound();
  return (await fetchSource(id)) ?? notFound();
});

export async function generateMetadata(
  props: PageProps<"/sources/[sourceId]">,
): Promise<Metadata> {
  const { sourceId } = await props.params;
  return { title: (await readSource(sourceId)).title };
}

// For each signal that a confirmed thesis counts for or against an assumption,
// the places where it does.
async function readUses() {
  const theses = await fetchTheses();
  const confirmed = await Promise.all(
    theses.items
      .filter(({ status }) => status === "confirmed")
      .map(({ id }) => fetchThesis(id)),
  );
  const uses = new Map<number, DocumentNote["uses"]>();

  for (const thesis of confirmed) {
    for (const assumption of thesis?.assumptions ?? []) {
      for (const { signal_id, impact } of assumption.impacts) {
        const side = sideOf(impact);
        if (side === "neither") continue;
        uses.set(signal_id, [
          ...(uses.get(signal_id) ?? []),
          {
            side,
            href: `/theses/${thesis?.id}${judgmentQuery(assumption.id, signal_id)}`,
            text: withoutPeriod(assumption.description),
          },
        ]);
      }
    }
  }
  return uses;
}

function toNote(
  signal: SourceSignalRead,
  number: number,
  found: boolean,
  uses: Map<number, DocumentNote["uses"]>,
  companyNames: Map<number, string>,
): DocumentNote {
  const company =
    companyNames.get(signal.company_id ?? 0) ??
    signal.company_name ??
    signal.extracted_company;
  const step = signal.node_name ?? signal.extracted_node;
  return {
    id: signal.id,
    number,
    type: sentenceCase(signal.signal_type),
    step: step ? { id: signal.node_id, name: step } : null,
    company: company ? { id: signal.company_id, name: company } : null,
    summary: signal.summary,
    quote: signal.evidence_text,
    found,
    tags: {
      sentiment: signal.sentiment,
      confidence_level: signal.confidence_level,
      salience: signal.salience,
      evidence_level: signal.evidence_level,
      evidence_directness: signal.evidence_directness,
      time_horizon: signal.time_horizon,
    },
    uses: uses.get(signal.id) ?? [],
  };
}

// Why a document shows no signals. The runs come newest first.
function describeNoSignals(runs: SourceExtractionRunRead[]) {
  const lastExtraction = runs.find((run) => run.status === "success");
  if (!lastExtraction) return "The model has not read this document yet.";
  return lastExtraction.model_provider === "MockProvider"
    ? "The last reading used the mock model. Its signals are made up, so they are not shown."
    : "The model read this document and kept no signals from it.";
}

function Facts({
  source,
  children,
}: {
  source: SourceDetailResponse;
  children: React.ReactNode;
}) {
  const facts = [
    ["From", source.source_name],
    ["Published", source.published_at && formatDate(source.published_at)],
    ["Retrieved", source.retrieved_at && formatDate(source.retrieved_at)],
    ["Language", formatEnum(source.language)],
    ["Region", sentenceCase(source.region)],
    [
      "Length",
      source.raw_text &&
        plural(source.raw_text.length, "character"),
    ],
    [
      "For Ask",
      `${source.search_index.embedded_chunk_count} of ${plural(source.search_index.chunk_count, "passage")} searchable`,
    ],
  ];

  return (
    <details className="wrap pb-12">
      <summary className="flex min-h-14 items-center border-t border-ink font-semibold">
        <span className="link">About this document and how it was read</span>
      </summary>
      <div className="grid gap-x-16 gap-y-8 pb-2 pt-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <div>
          <dl className="grid grid-cols-[7rem_minmax(0,1fr)] gap-y-1.5">
            {facts.map(([name, value]) => (
              <div key={name} className="contents">
                <dt className="text-muted">{name}</dt>
                <dd>{value || "Not recorded"}</dd>
              </div>
            ))}
          </dl>
          {children}
        </div>
        <div>
          <h2 className="font-bold">
            {source.extraction_runs.length
              ? "Every time the model read it"
              : "The model has not read it yet"}
          </h2>
          <ul className="mt-2">
            {source.extraction_runs.map((run) => (
              <li key={run.id} className="border-t border-line py-3">
                <p>
                  {formatStoredLocal(run.created_at)}, {run.model_name}:{" "}
                  {run.status}
                </p>
                <p className="text-[0.9375rem] text-muted">
                  Run {run.id}, {run.model_provider}, prompt{" "}
                  {run.prompt_version_id ?? "not recorded"},{" "}
                  {run.input_token_count?.toLocaleString("en-US") ?? "unknown"}{" "}
                  tokens in,{" "}
                  {run.output_token_count?.toLocaleString("en-US") ?? "unknown"}{" "}
                  out
                </p>
                {run.error_message ? (
                  <p className="notice notice-against mt-2">
                    {run.error_message}
                  </p>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </details>
  );
}

export default async function SourceDetailPage(
  props: PageProps<"/sources/[sourceId]">,
) {
  const { sourceId } = await props.params;
  const [source, capabilities, uses, companies] = await Promise.all([
    readSource(sourceId),
    fetchProviderCapabilities(),
    readUses(),
    fetchCompanies(),
  ]);
  const { signals, search_index: index } = source;
  const wasRead = source.extraction_runs.some(({ status }) => status === "success");

  const { paragraphs, missing } = markDocument(
    source.raw_text ?? "",
    signals.map(({ id, evidence_text }) => ({ id, quote: evidence_text })),
  );
  // Numbered in the order the text has them, then those it does not have.
  const inOrder = [...paragraphs.flatMap(({ starts }) => starts), ...missing];
  const notFoundIds = new Set(missing);
  const companyNames = new Map(
    companies.items.map(({ id, name, name_en }) => [
      id,
      companyLabel(name, name_en),
    ]),
  );
  const signalById = new Map(signals.map((signal) => [signal.id, signal]));
  const notes = inOrder.flatMap((id, position) => {
    const signal = signalById.get(id);
    return signal
      ? [toNote(signal, position + 1, !notFoundIds.has(id), uses, companyNames)]
      : [];
  });

  const extraction = (
    <ExtractionButton
      sourceId={source.id}
      capabilities={capabilities}
      again={wasRead}
    />
  );

  return (
    <>
      <PageHead
        title={source.title}
        action={
          wasRead && index.status === "indexed" ? null : (
            <>
              {wasRead ? null : extraction}
              <IndexingButton
                sourceId={source.id}
                searchIndex={index}
                capabilities={capabilities}
              />
            </>
          )
        }
      >
        <p className="text-lg text-muted">
          {sentenceCase(source.source_type)}, {formatDate(source.published_at)}.{" "}
          {signals.length
            ? `${plural(signals.length, "signal")} found.`
            : describeNoSignals(source.extraction_runs)}{" "}
          {index.status === "indexed" ? "Ask can search it." : ""}
        </p>
        {source.url ? (
          <a
            href={source.url}
            target="_blank"
            rel="noreferrer"
            className="link text-[0.9375rem] font-semibold"
          >
            The original
          </a>
        ) : null}
      </PageHead>

      {source.raw_text ? null : (
        <div className="wrap pb-7">
          <p className="notice">The text of this document was not stored.</p>
        </div>
      )}
      <DocumentViews
        paragraphs={source.raw_text ? paragraphs : []}
        notes={notes}
      />

      <Facts source={source}>
        {wasRead ? <div className="mt-6">{extraction}</div> : null}
      </Facts>
    </>
  );
}
