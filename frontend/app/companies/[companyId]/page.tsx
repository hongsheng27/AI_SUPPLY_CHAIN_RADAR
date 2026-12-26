import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { SignalRow } from "@/components/signal-entry";
import { PageHead, plural } from "@/components/workspace-ui";
import { fetchCompany } from "@/lib/api/workspace";
import { companyLabel } from "@/lib/supply-chain";

// The page and its title both need it; one request serves the two.
const readCompany = cache(async (companyId: string) => {
  if (!/^[1-9]\d*$/.test(companyId)) notFound();
  return (await fetchCompany(Number(companyId))) ?? notFound();
});

export async function generateMetadata(
  props: PageProps<"/companies/[companyId]">,
): Promise<Metadata> {
  const { companyId } = await props.params;
  const { name, name_en } = await readCompany(companyId);
  return { title: companyLabel(name, name_en) };
}

export default async function CompanyDetailPage(
  props: PageProps<"/companies/[companyId]">,
) {
  const { companyId } = await props.params;
  const company = await readCompany(companyId);
  const title = companyLabel(company.name, company.name_en);
  const listing = [
    title.includes(company.name_en ?? "") ? null : company.name_en,
    company.ticker,
    company.exchange,
    company.country,
  ].filter(Boolean);

  return (
    <>
      <PageHead title={title}>
        {listing.length ? (
          <p className="text-lg text-muted">{listing.join(", ")}</p>
        ) : null}
        {company.description ? (
          <p className="max-w-2xl text-lg">{company.description}</p>
        ) : null}
      </PageHead>

      <section className="sheet wrap border-y border-ink py-7">
        <h2 className="heading">Where it works in the chain</h2>
        {company.exposures.length ? (
          <ul className="mt-3 grid gap-x-14 gap-y-4 md:grid-cols-2">
            {company.exposures.map((exposure) => (
              <li key={exposure.id}>
                <Link
                  href={`/nodes/${exposure.node_id}`}
                  className="link text-lg font-semibold"
                >
                  {exposure.node_name}
                </Link>
                <p className="text-[0.9375rem] text-muted">
                  {exposure.source_document_id ? (
                    <Link
                      href={`/sources/${exposure.source_document_id}`}
                      className="link"
                    >
                      Stated in a document
                    </Link>
                  ) : (
                    "Entered by hand, no document behind it"
                  )}
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-2">It is not placed on any step yet.</p>
        )}
      </section>

      <section className="wrap pb-14 pt-8">
        <h2 className="heading mb-4">
          {company.recent_signals.length
            ? `What the documents say: the latest ${plural(company.recent_signals.length, "signal")}`
            : "No document says anything about it yet"}
        </h2>
        {company.recent_signals.map((signal) => (
          <SignalRow
            key={signal.id}
            signal={signal}
            about={
              signal.node_name
                ? {
                    what: "Step",
                    path: "/nodes",
                    named: { id: signal.node_id, name: signal.node_name },
                  }
                : null
            }
          />
        ))}
      </section>
    </>
  );
}
