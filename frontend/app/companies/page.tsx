import Link from "next/link";

import {
  EmptyState,
  WorkspaceHeader,
} from "@/components/workspace-ui";
import { fetchCompanies } from "@/lib/api/workspace";

export default async function CompaniesPage() {
  const companies = await fetchCompanies();
  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <WorkspaceHeader
        code="CMP"
        eyebrow="Research / Company context"
        title="Company graph"
        description="Stored company metadata, direct node exposures, and source-grounded signals. No fuzzy entity resolution or inferred relationships."
        meta={
          <span className="font-mono text-xs text-muted">
            {companies.total} persisted companies
          </span>
        }
      />
      <section className="mt-8">
        {companies.items.length === 0 ? (
          <EmptyState
            title="No companies are persisted."
            body="Seed or ingest verified company records before using this workspace."
          />
        ) : (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {companies.items.map((company) => (
              <Link
                key={company.id}
                href={`/companies/${company.id}`}
                className="group rounded-3xl border border-line bg-panel p-6 transition hover:-translate-y-0.5 hover:border-ink/25 hover:shadow-[0_12px_30px_rgba(39,54,46,0.08)]"
              >
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
                      {company.ticker ?? `Company #${company.id}`}
                    </p>
                    <h2 className="mt-2 text-xl font-semibold">
                      {company.name}
                    </h2>
                    {company.name_en &&
                    company.name_en !== company.name ? (
                      <p className="mt-1 text-xs text-muted">
                        {company.name_en}
                      </p>
                    ) : null}
                  </div>
                  <span className="text-muted transition group-hover:translate-x-1 group-hover:text-ink">
                    →
                  </span>
                </div>
                <dl className="mt-7 grid grid-cols-2 gap-3">
                  <div className="rounded-xl bg-canvas/70 p-3">
                    <dt className="text-[10px] text-muted">Direct exposures</dt>
                    <dd className="mt-1 text-lg font-semibold">
                      {company.exposure_count}
                    </dd>
                  </div>
                  <div className="rounded-xl bg-canvas/70 p-3">
                    <dt className="text-[10px] text-muted">Signals</dt>
                    <dd className="mt-1 text-lg font-semibold">
                      {company.signal_count}
                    </dd>
                  </div>
                </dl>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
