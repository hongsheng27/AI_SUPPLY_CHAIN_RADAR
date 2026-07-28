import Link from "next/link";

import {
  EmptyState,
  WorkspaceHeader,
} from "@/components/workspace-ui";
import { fetchEvaluationRuns } from "@/lib/api/workspace";

function resultRate(passed: number, total: number) {
  return total ? `${Math.round((passed / total) * 100)}%` : "—";
}

export default async function EvaluationPage() {
  const evaluation = await fetchEvaluationRuns();
  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <WorkspaceHeader
        code="EVAL"
        eyebrow="Validation / Stored baseline"
        title="Evaluation dashboard"
        description="Stored run metadata and expected-vs-actual results. This page never starts a new evaluation."
        meta={
          <span className="font-mono text-xs text-muted">
            {evaluation.labeled_case_count} labeled cases
          </span>
        }
      />
      <div className="mt-6 rounded-2xl border border-missing/25 bg-missing/8 p-4 text-xs leading-6 text-missing">
        {evaluation.limitation_note}
      </div>
      <section className="mt-8">
        {evaluation.items.length ? (
          <div className="space-y-4">
            {evaluation.items.map((run) => (
              <Link
                key={run.id}
                href={`/evaluation/${run.id}`}
                className="grid gap-5 rounded-3xl border border-line bg-panel p-6 transition hover:border-ink/25 md:grid-cols-[minmax(0,1fr)_repeat(4,110px)] md:items-center"
              >
                <div>
                  <p className="eyebrow">Evaluation run #{run.id}</p>
                  <h2 className="mt-2 font-semibold">
                    {run.model_provider} / {run.model_name}
                  </h2>
                  <p className="mt-1 text-xs text-muted">
                    {run.prompt_name ?? "Prompt not linked"}{" "}
                    {run.prompt_version ?? ""}
                  </p>
                </div>
                {[
                  ["Pass rate", resultRate(run.passed_cases, run.total_cases)],
                  ["Passed", run.passed_cases],
                  ["Partial", run.partial_cases],
                  ["Failed", run.failed_cases],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-xl bg-canvas/70 p-3">
                    <p className="text-[10px] text-muted">{label}</p>
                    <p className="mt-1 font-semibold">{value}</p>
                  </div>
                ))}
              </Link>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No evaluation runs."
            body="This dashboard reads stored runs only and will not create a baseline automatically."
          />
        )}
      </section>
    </div>
  );
}
