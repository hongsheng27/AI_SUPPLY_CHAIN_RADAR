import Link from "next/link";

import {
  EmptyState,
  WorkspaceHeader,
} from "@/components/workspace-ui";
import { fetchTheses } from "@/lib/api/workspace";

export default async function ThesesPage() {
  const theses = await fetchTheses();
  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <WorkspaceHeader
        code="THS"
        eyebrow="Validation / Assumption evidence"
        title="Thesis evidence"
        description="Workflow status and per-assumption evidence states derived at read time. No overall thesis verdict."
        meta={
          <div className="flex flex-wrap items-center gap-3">
            <span className="semantic-chip semantic-chip--missing">
              Evidence gaps visible
            </span>
            <Link
              href="/theses/new"
              className="inline-flex min-h-10 items-center rounded-xl bg-ink px-4 text-xs font-semibold text-panel transition hover:bg-support focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
            >
              New thesis
            </Link>
          </div>
        }
      />
      <div className="mt-6 rounded-2xl border border-source/25 bg-source/8 p-4 text-xs leading-6 text-source">
        Design sample: the theses below are hand-seeded rows, and any persisted
        impact was produced by a mock provider fixture. The narrative →
        decomposition → batch evidence-mapping loop is fully designed
        (docs/learning/week-10.md) but not implemented; the project is paused at
        the Week 9 baseline.
      </div>
      <section className="mt-8">
        {theses.items.length ? (
          <div className="space-y-4">
            {theses.items.map((thesis) => (
              <Link
                key={thesis.id}
                href={`/theses/${thesis.id}`}
                className="grid gap-5 rounded-3xl border border-line bg-panel p-6 transition hover:border-ink/25 md:grid-cols-[minmax(0,1fr)_140px_140px] md:items-center"
              >
                <div>
                  <p className="eyebrow">
                    Workflow · {thesis.status}
                  </p>
                  <h2 className="mt-3 text-lg font-semibold">
                    {thesis.title}
                  </h2>
                </div>
                <div className="rounded-xl bg-canvas/70 p-3 text-sm">
                  <p className="text-xs text-muted">Assumptions</p>
                  <p className="mt-1 font-semibold">
                    {thesis.assumption_count}
                  </p>
                </div>
                <div className="rounded-xl bg-missing/8 p-3 text-sm text-missing">
                  <p className="text-xs">Missing evidence</p>
                  <p className="mt-1 font-semibold">
                    {thesis.missing_evidence_count}
                  </p>
                </div>
              </Link>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No tracked theses."
            body="A thesis must be user-created; this page will not generate an investment narrative."
          />
        )}
      </section>
    </div>
  );
}
