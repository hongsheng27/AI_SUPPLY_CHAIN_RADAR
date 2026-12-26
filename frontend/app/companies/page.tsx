import type { Metadata } from "next";
import Link from "next/link";

import { PencilTally } from "@/components/pencil-canvas";
import { EmptyState, PageHead } from "@/components/workspace-ui";
import { fetchCompanies } from "@/lib/api/workspace";
import { companyLabel } from "@/lib/supply-chain";

export const metadata: Metadata = { title: "Companies" };

export default async function CompaniesPage() {
  const companies = await fetchCompanies();
  const rows = [...companies.items].sort(
    (a, b) => b.signal_count - a.signal_count,
  );
  const most = Math.max(1, ...rows.map(({ signal_count }) => signal_count));

  return (
    <>
      <PageHead title="Companies">
        <p className="text-lg text-muted">
          Those the documents say most about come first. One stroke is one
          signal.
        </p>
      </PageHead>
      {rows.length ? (
        <ul className="wrap grid gap-x-16 pb-14 lg:grid-cols-2">
          {rows.map((company) => (
            <li key={company.id} className="border-t border-line">
              <Link
                href={`/companies/${company.id}`}
                className="grid h-full grid-cols-[minmax(0,1fr)_minmax(0,1fr)] items-center gap-x-5 py-3 hover:bg-paper"
              >
                <span>
                  <span className="block break-keep font-semibold leading-snug">
                    {companyLabel(company.name, company.name_en)}
                  </span>
                  {company.ticker ? (
                    <span className="text-sm text-muted">
                      {company.ticker}
                      {company.exchange ? `, ${company.exchange}` : ""}
                    </span>
                  ) : null}
                </span>
                <span className="flex items-center gap-3">
                  <span className="w-7 shrink-0 text-right font-bold">
                    {company.signal_count}
                    <span className="sr-only"> signals</span>
                  </span>
                  {company.signal_count ? (
                    <PencilTally
                      count={company.signal_count}
                      most={most}
                      seed={company.id * 7}
                      className="h-8 w-full"
                    />
                  ) : null}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <div className="wrap">
          <EmptyState
            title="No companies yet"
            body="Companies are stored before documents are read, so that signals can be tied to them."
          />
        </div>
      )}
    </>
  );
}
