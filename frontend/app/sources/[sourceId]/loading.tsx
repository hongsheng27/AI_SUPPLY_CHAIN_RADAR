function StatSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="rounded-2xl border border-line bg-panel p-5"
    >
      <div className="h-2.5 w-20 rounded-full bg-line" />
      <div className="mt-4 h-8 w-12 rounded-xl bg-line" />
      <div className="mt-3 h-3 w-36 rounded-full bg-line" />
    </div>
  );
}

function EvidenceCardSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="rounded-3xl border border-line bg-panel p-6"
    >
      <div className="flex justify-between gap-4">
        <div className="flex gap-2">
          <div className="h-7 w-36 rounded-full bg-line" />
          <div className="h-7 w-20 rounded-full bg-line" />
        </div>
        <div className="h-3 w-16 rounded-full bg-line" />
      </div>

      <div className="mt-5 h-5 w-3/4 rounded-full bg-line" />
      <div className="mt-3 h-5 w-1/2 rounded-full bg-line" />
      <div className="mt-5 h-24 rounded-2xl bg-canvas" />

      <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {Array.from({ length: 5 }).map((_, index) => (
          <div
            key={index}
            className="h-16 rounded-xl border border-line bg-canvas/55"
          />
        ))}
      </div>
    </div>
  );
}

export default function SourceDetailLoading() {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-label="Loading source details"
      className="mx-auto w-full max-w-[1400px] animate-pulse px-5 py-8 sm:px-8 lg:px-10 lg:py-10"
    >
      <div className="h-3 w-32 rounded-full bg-line" />

      <header className="mt-6 border-b border-line pb-8">
        <div className="flex gap-3">
          <div className="h-7 w-32 rounded-full bg-line" />
          <div className="h-7 w-20 rounded-full bg-line" />
        </div>
        <div className="mt-5 h-12 w-[620px] max-w-full rounded-2xl bg-line" />
        <div className="mt-5 h-4 w-56 rounded-full bg-line" />
      </header>

      <section className="mt-8 grid gap-4 sm:grid-cols-3">
        {Array.from({ length: 3 }).map((_, index) => (
          <StatSkeleton key={index} />
        ))}
      </section>

      <section className="mt-8">
        <div className="border-b border-line pb-5">
          <div className="h-3 w-28 rounded-full bg-line" />
          <div className="mt-3 h-7 w-52 rounded-xl bg-line" />
        </div>

        <div className="mt-5 space-y-4">
          {Array.from({ length: 2 }).map((_, index) => (
            <EvidenceCardSkeleton key={index} />
          ))}
        </div>
      </section>

      <section
        aria-hidden="true"
        className="mt-10 border-t border-line pt-8"
      >
        <div className="h-3 w-32 rounded-full bg-line" />
        <div className="mt-3 h-7 w-48 rounded-xl bg-line" />
        <div className="mt-5 h-44 rounded-3xl border border-line bg-panel" />
      </section>

      <section
        aria-hidden="true"
        className="mt-10 border-t border-line pt-8"
      >
        <div className="h-3 w-28 rounded-full bg-line" />
        <div className="mt-3 h-7 w-40 rounded-xl bg-line" />
        <div className="mt-5 h-64 rounded-3xl border border-line bg-panel" />
      </section>

      <span className="sr-only">Loading source details…</span>
    </div>
  );
}
