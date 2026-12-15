import Link from "next/link";

import type { TraceableSignal } from "@/lib/api/workspace-contract";

export function formatEnum(value: string) {
  return value.replaceAll("_", " ");
}

export function plural(count: number, word: string) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

export function WorkspaceHeader({
  code,
  eyebrow,
  title,
  description,
  meta,
}: {
  code: string;
  eyebrow: string;
  title: string;
  description: string;
  meta?: React.ReactNode;
}) {
  return (
    <header className="flex flex-col gap-5 border-b border-line pb-8 lg:flex-row lg:items-end lg:justify-between">
      <div className="max-w-3xl">
        <div className="flex items-center gap-3">
          <span className="grid size-9 place-items-center rounded-xl border border-line bg-panel font-mono text-[10px] font-semibold tracking-[0.1em] text-muted">
            {code}
          </span>
          <p className="eyebrow">{eyebrow}</p>
        </div>
        <h1 className="mt-5 text-4xl font-semibold tracking-[-0.045em] sm:text-5xl">
          {title}
        </h1>
        <p className="mt-4 max-w-2xl text-base leading-7 text-muted">
          {description}
        </p>
      </div>
      {meta}
    </header>
  );
}

export function EmptyState({
  title,
  body,
}: {
  title: string;
  body: string;
}) {
  return (
    <div className="rounded-3xl border border-dashed border-line bg-panel/55 px-6 py-12 text-center">
      <p className="eyebrow">No persisted records</p>
      <h2 className="mt-3 text-xl font-semibold">{title}</h2>
      <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-muted">
        {body}
      </p>
    </div>
  );
}

export function TraceableSignalCard({
  signal,
}: {
  signal: TraceableSignal;
}) {
  return (
    <article className="rounded-2xl border border-line bg-panel p-5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="semantic-chip semantic-chip--source">
          {formatEnum(signal.signal_type)}
        </span>
        <span className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
          {signal.sentiment} · {signal.salience}
        </span>
      </div>
      <p className="mt-4 text-sm font-semibold leading-6">
        {signal.summary}
      </p>
      {signal.evidence_text ? (
        <blockquote className="mt-4 border-l-2 border-source/30 pl-4 text-xs leading-6 text-muted">
          {signal.evidence_text}
        </blockquote>
      ) : null}
      <div className="mt-4 flex flex-wrap gap-3 border-t border-line pt-4 text-xs">
        <Link
          href={`/sources/${signal.source_document_id}`}
          className="font-semibold text-source underline-offset-4 hover:underline"
        >
          {signal.source_title} →
        </Link>
        {signal.company_id ? (
          <Link
            href={`/companies/${signal.company_id}`}
            className="text-muted hover:text-ink"
          >
            {signal.company_name ?? `Company #${signal.company_id}`}
          </Link>
        ) : null}
        {signal.node_id ? (
          <Link
            href={`/nodes/${signal.node_id}`}
            className="text-muted hover:text-ink"
          >
            {signal.node_name ?? `Node #${signal.node_id}`}
          </Link>
        ) : null}
      </div>
    </article>
  );
}

export function WorkspaceLoading({ label }: { label: string }) {
  return (
    <div
      role="status"
      className="mx-auto w-full max-w-[1400px] animate-pulse px-5 py-8 sm:px-8 lg:px-10 lg:py-10"
    >
      <div className="h-9 w-9 rounded-xl bg-line" />
      <div className="mt-5 h-12 w-2/3 rounded-2xl bg-line" />
      <div className="mt-4 h-5 w-1/2 rounded-xl bg-line" />
      <div className="mt-10 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 6 }).map((_, index) => (
          <div
            key={index}
            className="h-44 rounded-3xl border border-line bg-panel"
          />
        ))}
      </div>
      <span className="sr-only">Loading {label}…</span>
    </div>
  );
}
