function SourceRowSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="grid gap-4 px-6 py-5 md:grid-cols-[minmax(0,1fr)_180px_120px_140px_140px] md:items-center"
    >
      <div>
        <div className="h-2.5 w-16 rounded-full bg-line" />
        <div className="mt-3 h-4 w-48 max-w-full rounded-full bg-line" />
      </div>

      <div className="h-6 w-28 rounded-full bg-line" />
      <div className="h-4 w-16 rounded-full bg-line" />
      <div className="h-4 w-20 rounded-full bg-line" />
      <div className="h-4 w-24 rounded-full bg-line" />
    </div>
  );
}

export default function SourcesLoading() {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-label="Loading source documents"
      className="mx-auto w-full max-w-[1400px] animate-pulse px-5 py-8 sm:px-8 lg:px-10 lg:py-10"
    >
      <header className="flex flex-col gap-5 border-b border-line pb-8 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <div className="h-9 w-44 rounded-xl bg-line" />
          <div className="mt-5 h-12 w-80 max-w-full rounded-2xl bg-line" />
          <div className="mt-4 h-5 w-[520px] max-w-full rounded-full bg-line" />
        </div>

        <div className="h-8 w-48 rounded-full bg-line" />
      </header>

      <section className="mt-8 overflow-hidden rounded-3xl border border-line bg-panel">
        <div className="hidden grid-cols-[minmax(0,1fr)_180px_120px_140px_140px] gap-4 border-b border-line bg-canvas/60 px-6 py-4 md:grid">
          {Array.from({ length: 5 }).map((_, index) => (
            <div
              key={index}
              className="h-2.5 w-16 rounded-full bg-line"
            />
          ))}
        </div>

        <div className="divide-y divide-line">
          {Array.from({ length: 4 }).map((_, index) => (
            <SourceRowSkeleton key={index} />
          ))}
        </div>
      </section>

      <span className="sr-only">Loading source documents…</span>
    </div>
  );
}
