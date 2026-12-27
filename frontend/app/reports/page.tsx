import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";

import { ReportForm } from "@/components/report-form";
import { EmptyState, PageHead } from "@/components/workspace-ui";
import { fetchReports } from "@/lib/api/workspace";
import { formatDate } from "@/lib/timeline";

export const metadata: Metadata = { title: "Weekly reports" };

function dateOnly(date: Date) {
  return date.toISOString().slice(0, 10);
}

export default async function ReportsPage() {
  // The dates below are the visitor's week, not the week of the build.
  await connection();
  const reports = await fetchReports();
  const end = new Date();
  const start = new Date(end);
  start.setUTCDate(start.getUTCDate() - 6);

  return (
    <>
      <PageHead title="Weekly reports">
        <p className="text-lg text-muted">
          Lists of the stored signals of a period, filled into a fixed template.
          No model writes them.
        </p>
      </PageHead>
      <div className="wrap grid gap-x-16 gap-y-10 pb-14 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <section>
          {reports.items.length ? (
            <ul>
              {reports.items.map((report) => (
                <li key={report.id} className="border-t border-line py-4">
                  <Link
                    href={`/reports/${report.id}`}
                    className="link text-lg font-semibold"
                  >
                    {report.title}
                  </Link>
                  <p className="text-sm text-muted">
                    {formatDate(report.start_date)} to{" "}
                    {formatDate(report.end_date)}
                  </p>
                  {report.summary ? (
                    <p className="mt-1">{report.summary}</p>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState
              title="No report yet"
              body="Choose a period to write the first one."
            />
          )}
        </section>
        <ReportForm
          defaultStartDate={dateOnly(start)}
          defaultEndDate={dateOnly(end)}
        />
      </div>
    </>
  );
}
