import Link from "next/link";
import { notFound } from "next/navigation";

import {
  formatEnum,
  TraceableSignalCard,
} from "@/components/workspace-ui";
import { fetchThesis } from "@/lib/api/workspace";

function evidenceClass(state: string) {
  if (state === "supported_by_current_evidence")
    return "semantic-chip--support";
  if (state === "challenged_by_current_evidence")
    return "semantic-chip--weaken";
  if (state === "mixed_evidence") return "semantic-chip--mixed";
  if (state === "inconclusive_evidence") return "semantic-chip--neutral";
  return "semantic-chip--missing";
}

function impactClass(impact: string) {
  if (impact === "support") return "semantic-chip--support";
  if (impact === "weaken") return "semantic-chip--weaken";
  return "semantic-chip--neutral";
}

export default async function ThesisDetailPage(
  props: PageProps<"/theses/[thesisId]">,
) {
  const { thesisId } = await props.params;
  if (!/^[1-9]\d*$/.test(thesisId)) notFound();
  const thesis = await fetchThesis(Number(thesisId));
  if (!thesis) notFound();

  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <Link href="/theses" className="eyebrow hover:text-ink">
        ← Back to theses
      </Link>
      <header className="mt-7 border-b border-line pb-8">
        <div className="flex flex-wrap items-center gap-3">
          <span className="semantic-chip semantic-chip--source">
            Workflow · {thesis.status}
          </span>
          {thesis.related_node_id ? (
            <Link
              href={`/nodes/${thesis.related_node_id}`}
              className="text-xs text-source hover:underline"
            >
              {thesis.related_node_name ?? "Related node"} →
            </Link>
          ) : null}
        </div>
        <h1 className="mt-5 max-w-5xl text-4xl font-semibold tracking-[-0.045em]">
          {thesis.title}
        </h1>
        <p className="mt-4 max-w-4xl text-sm leading-7 text-muted">
          {thesis.description ?? "No thesis description persisted."}
        </p>
      </header>

      <div className="mt-6 rounded-2xl border border-missing/25 bg-missing/8 p-4 text-xs leading-6 text-missing">
        {thesis.boundary_note}
      </div>

      <div className="mt-4 rounded-2xl border border-source/25 bg-source/8 p-4 text-xs leading-6 text-source">
        Design sample: this thesis and its assumptions are hand-seeded rows, and
        any persisted impact was produced by a mock provider fixture. The
        narrative → decomposition → batch evidence-mapping loop is fully
        designed (docs/learning/week-10.md) but not implemented; the project is
        paused at the Week 9 baseline.
      </div>

      <section className="mt-8 space-y-5">
        {thesis.assumptions.map((assumption, index) => (
          <article
            key={assumption.id}
            className="rounded-3xl border border-line bg-panel p-6 sm:p-8"
          >
            <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p className="eyebrow">
                  Assumption {index + 1} · Importance {assumption.importance}
                </p>
                <h2 className="mt-3 max-w-4xl text-xl font-semibold leading-8">
                  {assumption.description}
                </h2>
              </div>
              <span
                className={`semantic-chip shrink-0 ${evidenceClass(
                  assumption.evidence_state,
                )}`}
              >
                {formatEnum(assumption.evidence_state)}
              </span>
            </div>

            {assumption.impacts.length ? (
              <div className="mt-7 space-y-5 border-t border-line pt-6">
                {assumption.impacts.map((impact) => (
                  <div key={impact.id}>
                    <div className="flex flex-wrap gap-2 text-xs">
                      <span
                        className={`semantic-chip ${impactClass(impact.impact)}`}
                      >
                        {impact.impact}
                      </span>
                      <span className="semantic-chip semantic-chip--source">
                        weight · {impact.impact_weight}
                      </span>
                      <span className="semantic-chip semantic-chip--source">
                        graph · {formatEnum(impact.graph_distance)}
                      </span>
                    </div>
                    {impact.reason ? (
                      <p className="mt-3 text-sm leading-6">
                        {impact.reason}
                      </p>
                    ) : null}
                    <div className="mt-4">
                      <TraceableSignalCard signal={impact.signal} />
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="mt-6 rounded-2xl border border-dashed border-missing/30 bg-missing/6 p-5">
                <p className="text-sm font-semibold text-missing">
                  Missing evidence
                </p>
                <p className="mt-2 text-xs leading-5 text-muted">
                  No ThesisImpact rows point to this assumption. Missing does
                  not mean weaken.
                </p>
              </div>
            )}
          </article>
        ))}
      </section>
    </div>
  );
}
