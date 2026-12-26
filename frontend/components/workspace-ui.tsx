import Link from "next/link";

import type { TraceableSignal } from "@/lib/api/workspace-contract";

export function formatEnum(value: string) {
  return value.replaceAll("_", " ");
}

// A stored value as the start of a line: "capacity_expansion" is
// "Capacity expansion".
export function sentenceCase(value: string) {
  const words = formatEnum(value);
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function plural(count: number, word: string) {
  return `${count.toLocaleString("en-US")} ${word}${count === 1 ? "" : "s"}`;
}

const PROVIDER_NAME: Record<string, string> = {
  claude: "Claude",
  deepinfra: "DeepInfra",
  voyage: "Voyage",
  mock: "the built-in test model",
};

// Whom a button is about to call, as a person would write it.
export function providerName(provider: string | null) {
  return provider ? (PROVIDER_NAME[provider] ?? provider) : "the model";
}

export function BackLink({
  href,
  children,
}: {
  href: string;
  children: React.ReactNode;
}) {
  return (
    <Link href={href} className="link text-[0.9375rem] font-semibold">
      {children}
    </Link>
  );
}

// The top of every page: a large title, what it is in a line, and at most one
// or two actions beside it.
export function PageHead({
  above,
  title,
  action,
  children,
}: {
  above?: React.ReactNode;
  title: string;
  action?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <header className="wrap flex flex-wrap items-end justify-between gap-x-12 gap-y-5 pb-7 pt-9">
      <div className="flex min-w-0 max-w-[52rem] flex-[1_1_20rem] flex-col items-start gap-3">
        {above}
        <h1 className="title">{title}</h1>
        {children}
      </div>
      {action ? <div className="flex flex-wrap gap-2.5">{action}</div> : null}
    </header>
  );
}

export function EmptyState({
  title,
  body,
  children,
}: {
  title: string;
  body: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="sheet border-y border-ink px-6 py-12">
      <h2 className="heading">{title}</h2>
      <p className="mt-2 max-w-xl text-muted">{body}</p>
      {children ? <div className="mt-5">{children}</div> : null}
    </div>
  );
}

// One signal on a company's or a step's page: what the model took from the
// document on the left, the document's own words on the right.
export function SignalRow({ signal }: { signal: TraceableSignal }) {
  return (
    <article className="grid gap-x-14 gap-y-3 border-t border-line py-5 md:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]">
      <div>
        <p className="text-sm text-muted">
          {sentenceCase(signal.signal_type)}
          {signal.node_id && signal.node_name ? (
            <>
              {", "}
              <Link href={`/nodes/${signal.node_id}`} className="link">
                {signal.node_name}
              </Link>
            </>
          ) : null}
        </p>
        <p className="mt-1 text-[1.0625rem] font-semibold leading-snug">
          {signal.summary}
        </p>
        {signal.company_id && signal.company_name ? (
          <p className="mt-1 text-[0.9375rem]">
            <Link href={`/companies/${signal.company_id}`} className="link">
              {signal.company_name}
            </Link>
          </p>
        ) : null}
      </div>
      <div>
        {signal.evidence_text ? (
          <blockquote className="font-serif text-[1.1875rem] leading-normal">
            “{signal.evidence_text}”
          </blockquote>
        ) : (
          <p className="text-muted">No quote was kept for this signal.</p>
        )}
        <Link
          href={signalHref(signal.source_document_id, signal.id)}
          className="link mt-2 inline-block text-[0.9375rem] font-semibold"
        >
          {signal.source_title}
        </Link>
      </div>
    </article>
  );
}

// Opens the document at the signal's own sentence.
export function signalHref(sourceId: number, signalId: number) {
  return `/sources/${sourceId}?view=text&signal=${signalId}#signal-${signalId}`;
}

export function WorkspaceLoading({ label }: { label: string }) {
  return (
    <div role="status">
      <div className="wrap animate-pulse pb-7 pt-9">
        <div className="h-11 w-3/5 bg-line" />
        <div className="mt-4 h-5 w-2/5 bg-line" />
      </div>
      <div className="sheet h-[26rem] border-y border-ink" />
      <span className="sr-only">Loading {label}…</span>
    </div>
  );
}
