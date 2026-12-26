import Link from "next/link";
import { notFound } from "next/navigation";

import {
  EmptyState,
  formatEnum,
  TraceableSignalCard,
} from "@/components/workspace-ui";
import { fetchCompany } from "@/lib/api/workspace";

export default async function CompanyDetailPage(
  props: PageProps<"/companies/[companyId]">,
) {
  const { companyId } = await props.params;
  if (!/^[1-9]\d*$/.test(companyId)) notFound();
  const company = await fetchCompany(Number(companyId));
  if (!company) notFound();
  const englishName =
    company.name_en !== company.name ? company.name_en : null;

  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <Link href="/companies" className="eyebrow hover:text-ink">
        ← Back to companies
      </Link>
      <header className="mt-7 border-b border-line pb-8">
        <div className="flex flex-wrap items-center gap-3">
          <span className="semantic-chip semantic-chip--source">
            {company.ticker ?? `Company #${company.id}`}
          </span>
          <span className="text-xs text-muted">
            {company.exchange ?? "Exchange not recorded"}
          </span>
        </div>
        <h1 className="mt-5 text-4xl font-semibold tracking-[-0.045em] sm:text-5xl">
          {company.name}
        </h1>
        {englishName ? (
          <p className="mt-2 text-lg text-muted">{englishName}</p>
        ) : null}
        {company.description || !englishName ? (
          <p className="mt-4 max-w-3xl text-sm leading-7 text-muted">
            {company.description ?? "No company description is persisted."}
          </p>
        ) : null}
      </header>

      <section className="mt-8">
        <p className="eyebrow">Direct stored exposure</p>
        <h2 className="mt-2 text-2xl font-semibold">Supply-chain nodes</h2>
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {company.exposures.length ? (
            company.exposures.map((exposure) => (
              <article
                key={exposure.id}
                className="rounded-2xl border border-line bg-panel p-5"
              >
                <div className="flex items-center justify-between gap-4">
                  <Link
                    href={`/nodes/${exposure.node_id}`}
                    className="font-semibold text-source hover:underline"
                  >
                    {exposure.node_name} →
                  </Link>
                  <span className="font-mono text-[10px] uppercase text-muted">
                    {formatEnum(exposure.exposure_type)}
                  </span>
                </div>
                {exposure.description ? (
                  <p className="mt-3 text-sm leading-6 text-muted">
                    {exposure.description}
                  </p>
                ) : null}
                {exposure.schema_warning ? (
                  <p className="mt-4 rounded-xl border border-missing/20 bg-missing/7 p-3 text-xs leading-5 text-missing">
                    {exposure.schema_warning}
                  </p>
                ) : null}
              </article>
            ))
          ) : (
            <div className="md:col-span-2">
              <EmptyState
                title="No direct node exposures."
                body="This page does not infer graph relationships that are absent from the database."
              />
            </div>
          )}
        </div>
      </section>

      <section className="mt-10 border-t border-line pt-8">
        <p className="eyebrow">Source-grounded evidence</p>
        <h2 className="mt-2 text-2xl font-semibold">Recent signals</h2>
        <div className="mt-5 grid gap-4 xl:grid-cols-2">
          {company.recent_signals.length ? (
            company.recent_signals.map((signal) => (
              <TraceableSignalCard key={signal.id} signal={signal} />
            ))
          ) : (
            <div className="xl:col-span-2">
              <EmptyState
                title="No source-grounded signals."
                body="Stored graph exposure is not treated as extracted source evidence."
              />
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
