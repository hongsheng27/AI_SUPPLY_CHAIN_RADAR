import Link from "next/link";

import {
  Ratings,
  type SignalTags,
  ToneTag,
  TypeTag,
} from "@/components/signal-tags";
import { sentenceCase, signalHref } from "@/components/workspace-ui";
import type { TraceableSignal } from "@/lib/api/workspace-contract";

// Without an id, the model named it but the graph does not have it.
export type Named = { id: number | null; name: string };

// What a signal is about: linked, named by the model but not on the graph, or
// not named at all.
export function About({
  what,
  path,
  named,
}: {
  what: string;
  path: string;
  named: Named | null;
}) {
  return (
    <div className="flex gap-2">
      <dt className="text-muted">{what}</dt>
      <dd>
        {named === null ? (
          <span className="text-muted">none named</span>
        ) : named.id === null ? (
          <>
            {named.name}
            <span className="text-muted">, not on the graph</span>
          </>
        ) : (
          <Link href={`${path}/${named.id}`} className="link font-semibold">
            {named.name}
          </Link>
        )}
      </dd>
    </div>
  );
}

// One signal in a list, the same on every page: what the model took from the
// document, the document's own words, and all its tags. `children` says what it
// is about and where to read on.
export function SignalEntry({
  type,
  summary,
  quote,
  tags,
  children,
}: {
  // "Capacity expansion"
  type: string;
  summary: string;
  quote: string | null;
  tags: SignalTags;
  children: React.ReactNode;
}) {
  return (
    <div className="grid gap-x-5 gap-y-4 lg:grid-cols-[minmax(0,1fr)_16rem]">
      <div className="max-w-[47rem]">
        <p className="flex flex-wrap gap-1.5">
          <TypeTag>{type}</TypeTag>
          <ToneTag tone={tags.sentiment} />
        </p>
        <p className="mt-2.5 text-[1.1875rem] font-bold leading-snug">
          {summary}
        </p>
        {quote ? (
          <blockquote className="mt-2 font-serif text-[1.0625rem] leading-relaxed">
            “{quote}”
          </blockquote>
        ) : (
          <p className="mt-2 text-muted">No quote was kept for this signal.</p>
        )}
        {children}
      </div>
      <Ratings
        tags={tags}
        className="max-lg:grid max-lg:gap-x-6 sm:max-lg:grid-cols-2"
      />
    </div>
  );
}

// A signal on the page of a company or a step. `about` is the one of the two
// that the page is not about.
export function SignalRow({
  signal,
  about,
}: {
  signal: TraceableSignal;
  about: { what: string; path: string; named: Named } | null;
}) {
  return (
    <article className="border-t border-line py-6">
      <SignalEntry
        type={sentenceCase(signal.signal_type)}
        summary={signal.summary}
        quote={signal.evidence_text}
        tags={signal}
      >
        {about ? (
          <dl className="mt-2.5 text-[0.9375rem]">
            <About {...about} />
          </dl>
        ) : null}
        <Link
          href={signalHref(signal.source_document_id, signal.id)}
          className="link mt-2.5 inline-block text-[0.9375rem] font-semibold"
        >
          {signal.source_title}
        </Link>
      </SignalEntry>
    </article>
  );
}
