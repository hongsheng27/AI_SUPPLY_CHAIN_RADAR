import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { BackLink, PageHead } from "@/components/workspace-ui";
import { fetchReport } from "@/lib/api/workspace";
import { formatDate } from "@/lib/timeline";

export const metadata: Metadata = { title: "Weekly report" };

export default async function ReportDetailPage(
  props: PageProps<"/reports/[reportId]">,
) {
  const { reportId } = await props.params;
  if (!/^[1-9]\d*$/.test(reportId)) notFound();
  const report = await fetchReport(Number(reportId));
  if (!report) notFound();

  return (
    <>
      <PageHead
        above={<BackLink href="/reports">Weekly reports</BackLink>}
        title={report.title}
      >
        <p className="text-lg text-muted">
          {formatDate(report.start_date)} to {formatDate(report.end_date)}
        </p>
        {report.summary ? <p className="text-lg">{report.summary}</p> : null}
      </PageHead>
      <div className="wrap pb-14">
        <article className="max-w-4xl whitespace-pre-wrap border-t border-ink pt-6 leading-relaxed">
          {report.content}
        </article>
        <p className="mt-6 text-sm text-muted">
          Filled into a fixed template from the stored signals. The numbers it
          gives are document numbers.
        </p>
      </div>
    </>
  );
}
