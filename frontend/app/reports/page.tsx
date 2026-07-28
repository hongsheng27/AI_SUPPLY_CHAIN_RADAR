import Link from "next/link";

import { ReportForm } from "@/components/report-form";
import {
  EmptyState,
  WorkspaceHeader,
} from "@/components/workspace-ui";
import { fetchReports } from "@/lib/api/workspace";

function dateOnly(date: Date) {
  return date.toISOString().slice(0, 10);
}

export default async function ReportsPage() {
  const reports = await fetchReports();
  const end = new Date();
  const start = new Date(end);
  start.setUTCDate(start.getUTCDate() - 6);

  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <WorkspaceHeader
        code="RPT"
        eyebrow="Reporting / Deterministic output"
        title="Weekly reports"
        description="Persisted evidence snapshots generated from SQL and a deterministic template. No hidden LLM prose."
      />
      <div className="mt-8 grid gap-6 xl:grid-cols-[minmax(0,1.35fr)_360px]">
        <section>
          {reports.items.length ? (
            <div className="space-y-4">
              {reports.items.map((report) => (
                <Link
                  key={report.id}
                  href={`/reports/${report.id}`}
                  className="block rounded-3xl border border-line bg-panel p-6 transition hover:border-ink/25"
                >
                  <p className="eyebrow">
                    {report.start_date} → {report.end_date}
                  </p>
                  <h2 className="mt-3 text-lg font-semibold">
                    {report.title}
                  </h2>
                  <p className="mt-3 text-sm leading-6 text-muted">
                    {report.summary ?? "No report summary."}
                  </p>
                </Link>
              ))}
            </div>
          ) : (
            <EmptyState
              title="No weekly reports."
              body="Generate a deterministic snapshot when you are ready. Page load does not write a report."
            />
          )}
        </section>
        <aside>
          <ReportForm
            defaultStartDate={dateOnly(start)}
            defaultEndDate={dateOnly(end)}
          />
        </aside>
      </div>
    </div>
  );
}
