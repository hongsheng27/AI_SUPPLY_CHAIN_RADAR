import type { Metadata } from "next";
import Link from "next/link";

import { EmptyState, PageHead, plural } from "@/components/workspace-ui";
import { fetchEvaluationRuns } from "@/lib/api/workspace";

export const metadata: Metadata = { title: "Extraction checks" };

export default async function EvaluationPage() {
  const evaluation = await fetchEvaluationRuns();

  return (
    <>
      <PageHead title="Extraction checks">
        <p className="text-lg text-muted">
          Stored runs that compare what the model extracted with{" "}
          {plural(evaluation.labeled_case_count, "labelled example")}. Opening
          this page starts no run.
        </p>
        {evaluation.items.length ? (
          <p className="notice">{evaluation.limitation_note}</p>
        ) : null}
      </PageHead>
      <div className="wrap pb-14">
        {evaluation.items.length ? (
          <ul>
            {evaluation.items.map((run) => (
              <li key={run.id} className="border-t border-line">
                <Link
                  href={`/evaluation/${run.id}`}
                  className="grid gap-x-14 gap-y-1 py-4 hover:bg-paper md:grid-cols-2"
                >
                  <span>
                    <span className="block font-semibold">{run.model_name}</span>
                    <span className="text-sm text-muted">
                      {run.model_provider}, prompt{" "}
                      {run.prompt_version ?? "not recorded"}
                    </span>
                  </span>
                  <span>
                    <b>
                      {run.passed_cases} of {run.total_cases} right
                    </b>
                    , {run.partial_cases} partly, {run.failed_cases} wrong
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState
            title="No run is stored"
            body="The results of the checks that were run by script are in docs/evaluation.md."
          />
        )}
      </div>
    </>
  );
}
