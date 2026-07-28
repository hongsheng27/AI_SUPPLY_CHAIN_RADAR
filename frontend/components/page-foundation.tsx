import Link from "next/link";

type PageFoundationProps = {
  code: string;
  eyebrow: string;
  title: string;
  description: string;
  readsFrom: string[];
  nextSlice: string;
  explicitAction?: string;
};

export function PageFoundation({
  code,
  eyebrow,
  title,
  description,
  readsFrom,
  nextSlice,
  explicitAction = "None. This page is read-only.",
}: PageFoundationProps) {
  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <div className="flex flex-col gap-5 border-b border-line pb-8 lg:flex-row lg:items-end lg:justify-between">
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
        <span className="w-fit rounded-full border border-missing/25 bg-missing/8 px-3 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-missing">
          API contract pending
        </span>
      </div>

      <section className="mt-8 grid gap-5 lg:grid-cols-[minmax(0,1.35fr)_minmax(320px,0.65fr)]">
        <div className="relative min-h-[420px] overflow-hidden rounded-3xl border border-dashed border-ink/18 bg-panel p-6 sm:p-8">
          <div className="absolute right-0 top-0 size-52 translate-x-1/3 -translate-y-1/3 rounded-full border border-line" />
          <div className="absolute right-0 top-0 size-32 translate-x-1/4 -translate-y-1/4 rounded-full border border-line" />

          <div className="relative flex h-full max-w-xl flex-col justify-between">
            <div>
              <p className="eyebrow">Honest empty state</p>
              <h2 className="mt-4 text-2xl font-semibold tracking-[-0.03em]">
                The route is ready. Product data is not mocked.
              </h2>
              <p className="mt-3 text-sm leading-6 text-muted">
                This workspace will be connected after its Pydantic read model
                and FastAPI endpoint are verified against the current database.
              </p>
            </div>

            <div className="mt-12 rounded-2xl border border-line bg-canvas/70 p-5">
              <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">
                Next vertical slice
              </p>
              <p className="mt-3 text-sm font-medium leading-6">{nextSlice}</p>
            </div>
          </div>
        </div>

        <aside className="space-y-5">
          <div className="rounded-3xl border border-line bg-panel p-6">
            <p className="eyebrow">Read model inputs</p>
            <ul className="mt-5 space-y-3">
              {readsFrom.map((source) => (
                <li
                  key={source}
                  className="flex items-center gap-3 text-sm font-medium"
                >
                  <span className="size-1.5 rounded-full bg-source" />
                  <code className="font-mono text-[12px]">{source}</code>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-3xl border border-line bg-[#e8eee7] p-6">
            <p className="eyebrow">LLM boundary</p>
            <p className="mt-4 text-sm font-medium leading-6">
              {explicitAction}
            </p>
            <p className="mt-3 text-xs leading-5 text-muted">
              Page load, navigation, filtering, and detail expansion remain
              read-only.
            </p>
          </div>

          <Link
            href="/"
            className="inline-flex min-h-11 w-full items-center justify-between rounded-2xl border border-line bg-panel px-5 text-sm font-semibold transition hover:border-ink/25 hover:bg-white"
          >
            Back to workspace map
            <span aria-hidden>↗</span>
          </Link>
        </aside>
      </section>
    </div>
  );
}
