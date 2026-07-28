import Link from "next/link";
import { notFound } from "next/navigation";

import { fetchReport } from "@/lib/api/workspace";

export default async function ReportDetailPage(
  props: PageProps<"/reports/[reportId]">,
) {
  const { reportId } = await props.params;
  if (!/^[1-9]\d*$/.test(reportId)) notFound();
  const report = await fetchReport(Number(reportId));
  if (!report) notFound();

  return (
    <div className="mx-auto w-full max-w-5xl px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <Link href="/reports" className="eyebrow hover:text-ink">
        ← Back to reports
      </Link>
      <header className="mt-7 border-b border-line pb-8">
        <p className="eyebrow">
          {report.start_date} → {report.end_date}
        </p>
        <h1 className="mt-4 text-4xl font-semibold tracking-[-0.045em]">
          {report.title}
        </h1>
        <p className="mt-4 text-sm leading-7 text-muted">
          {report.summary}
        </p>
      </header>
      <article className="mt-8 whitespace-pre-wrap rounded-3xl border border-line bg-panel p-6 font-mono text-xs leading-7 sm:p-8">
        {report.content}
      </article>
      <p className="mt-5 text-xs leading-5 text-muted">
        Generated deterministically from persisted rows. Source references use
        SourceDocument IDs and can be verified in the source workspace.
      </p>
    </div>
  );
}
