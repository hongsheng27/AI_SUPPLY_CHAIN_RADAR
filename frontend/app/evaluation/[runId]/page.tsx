import Link from "next/link";
import { notFound } from "next/navigation";

import { formatEnum } from "@/components/workspace-ui";
import { fetchEvaluationRun } from "@/lib/api/workspace";

function statusClass(value: string) {
  if (value === "pass") return "semantic-chip--support";
  if (value === "fail") return "border-weaken/20 bg-weaken/8 text-weaken";
  return "semantic-chip--missing";
}

export default async function EvaluationRunPage(
  props: PageProps<"/evaluation/[runId]">,
) {
  const { runId } = await props.params;
  if (!/^[1-9]\d*$/.test(runId)) notFound();
  const run = await fetchEvaluationRun(Number(runId));
  if (!run) notFound();
  const metricEntries = Object.entries(run.metrics ?? {}).filter(
    ([, value]) => typeof value === "number",
  );

  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <Link href="/evaluation" className="eyebrow hover:text-ink">
        ← Back to evaluation
      </Link>
      <header className="mt-7 border-b border-line pb-8">
        <p className="eyebrow">Stored run #{run.id}</p>
        <h1 className="mt-4 text-4xl font-semibold tracking-[-0.045em]">
          {run.model_provider} / {run.model_name}
        </h1>
        <p className="mt-3 text-sm text-muted">
          {run.prompt_name ?? "Prompt not linked"} ·{" "}
          {run.prompt_version ?? "version not recorded"}
        </p>
      </header>

      <section className="mt-8 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Total", run.total_cases],
          ["Passed", run.passed_cases],
          ["Partial", run.partial_cases],
          ["Failed", run.failed_cases],
        ].map(([label, value]) => (
          <article key={label} className="rounded-2xl border border-line bg-panel p-5">
            <p className="eyebrow">{label}</p>
            <p className="mt-3 text-3xl font-semibold">{value}</p>
          </article>
        ))}
      </section>

      <section className="mt-8 rounded-3xl border border-line bg-panel p-6">
        <p className="eyebrow">Field-level metrics</p>
        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {metricEntries.map(([key, value]) => (
            <div key={key} className="rounded-xl bg-canvas/70 p-4">
              <p className="text-[10px] text-muted">{formatEnum(key)}</p>
              <p className="mt-2 font-mono text-lg font-semibold">
                {typeof value === "number" && value <= 1
                  ? `${Math.round(value * 100)}%`
                  : String(value)}
              </p>
            </div>
          ))}
        </div>
      </section>

      <section className="mt-10">
        <p className="eyebrow">Case drill-down</p>
        <h2 className="mt-2 text-2xl font-semibold">Expected vs actual</h2>
        <div className="mt-5 space-y-4">
          {run.results.map((result) => (
            <article
              key={result.id}
              className="rounded-3xl border border-line bg-panel p-6"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className={`semantic-chip ${statusClass(result.result)}`}>
                  {result.result}
                </span>
                {result.source_document_id ? (
                  <Link
                    href={`/sources/${result.source_document_id}`}
                    className="text-xs font-semibold text-source hover:underline"
                  >
                    {result.source_title ?? "Source"} →
                  </Link>
                ) : null}
              </div>
              <p className="mt-4 line-clamp-3 text-xs leading-6 text-muted">
                {result.input_text}
              </p>
              <div className="mt-5 grid gap-3 md:grid-cols-3">
                {[
                  [
                    "Company",
                    result.expected_company_name,
                    result.actual_company_name,
                  ],
                  [
                    "Node",
                    result.expected_node_name,
                    result.actual_node_name,
                  ],
                  [
                    "Signal type",
                    result.expected_signal_type,
                    result.actual_signal_type,
                  ],
                ].map(([label, expected, actual]) => (
                  <div key={label} className="rounded-xl bg-canvas/70 p-4 text-xs">
                    <p className="font-semibold">{label}</p>
                    <p className="mt-2 text-muted">
                      Expected: {expected ?? "null"}
                    </p>
                    <p className="mt-1">Actual: {actual ?? "null"}</p>
                  </div>
                ))}
              </div>
            </article>
          ))}
        </div>
      </section>

      <p className="mt-8 rounded-2xl border border-missing/20 bg-missing/7 p-4 text-xs leading-6 text-missing">
        {run.limitation_note}
      </p>
    </div>
  );
}
