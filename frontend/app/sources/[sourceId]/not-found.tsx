import Link from "next/link";

export default function SourceNotFound() {
  return (
    <div className="mx-auto grid min-h-[calc(100vh-4rem)] w-full max-w-[1400px] place-items-center px-5 py-12 sm:px-8 lg:px-10">
      <section className="w-full max-w-3xl overflow-hidden rounded-3xl border border-line bg-panel">
        <div className="border-b border-line bg-canvas/55 px-6 py-5 sm:px-8">
          <div className="flex items-center gap-3">
            <span className="grid size-10 place-items-center rounded-xl border border-missing/25 bg-missing/8 font-mono text-xs font-semibold text-missing">
              404
            </span>
            <p className="eyebrow">Research / Source unavailable</p>
          </div>
        </div>

        <div className="px-6 py-10 sm:px-8 sm:py-12">
          <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-missing">
            Source record not found
          </p>

          <h1 className="mt-4 max-w-2xl text-4xl font-semibold tracking-[-0.045em] sm:text-5xl">
            This source record is unavailable.
          </h1>

          <p className="mt-5 max-w-2xl text-sm leading-7 text-muted">
            The identifier may be invalid, or the SourceDocument may
            not exist in the persisted corpus. No replacement source
            or evidence has been inferred.
          </p>

          <div className="mt-7 rounded-2xl border border-line bg-canvas/55 p-5">
            <p className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-muted">
              Evidence boundary
            </p>
            <p className="mt-2 text-sm leading-6 text-ink">
              Missing records remain missing. This page does not call
              an LLM or fabricate source content.
            </p>
          </div>

          <Link
            href="/sources"
            className="mt-8 inline-flex min-h-11 items-center rounded-xl bg-ink px-5 text-sm font-semibold text-white transition hover:bg-ink/90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
          >
            Return to sources
          </Link>
        </div>
      </section>
    </div>
  );
}
