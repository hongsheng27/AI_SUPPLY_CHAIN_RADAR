import Link from "next/link";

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
