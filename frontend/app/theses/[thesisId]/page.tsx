import Link from "next/link";
import { notFound } from "next/navigation";

import { EvidenceGap } from "@/components/evidence-gap";
import { MappingRunList } from "@/components/mapping-run-list";
import { ThesisConfirmPanel } from "@/components/thesis-confirm-panel";
import { ThesisEvidenceMapping } from "@/components/thesis-evidence-mapping";
import {
  formatEnum,
  TraceableSignalCard,
} from "@/components/workspace-ui";
import {
  fetchProviderCapabilities,
  fetchThesis,
  fetchThesisRuns,
} from "@/lib/api/workspace";
import type {
  ImpactWeight,
  ThesisDetailResponse,
  ThesisImpact,
} from "@/lib/api/workspace-contract";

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

const WEIGHTS: ImpactWeight[] = ["high", "medium", "low", "unknown"];

function directionCount(
  impacts: ThesisImpact[],
  direction: "support" | "weaken",
) {
  const matching = impacts.filter((impact) => impact.impact === direction);
  const byWeight = WEIGHTS.map((weight) => ({
    weight,
    count: matching.filter((impact) => impact.impact_weight === weight).length,
  }))
    .filter(({ count }) => count > 0)
    .map(({ weight, count }) => `${weight} ${count}`);
  const label = direction === "support" ? "Support" : "Weaken";

  return byWeight.length
    ? `${label} ${matching.length} (${byWeight.join(" · ")})`
    : `${label} 0`;
}

// Beside the state: how many judgments point each way, by weight. A state
// says which directions are there, not how many (week-10.md §2.1), so one
// weaken and a hundred supports are both "mixed".
function DirectionCounts({ impacts }: { impacts: ThesisImpact[] }) {
  const neither = impacts.filter(
    (impact) => impact.impact !== "support" && impact.impact !== "weaken",
  ).length;

  return (
    <p className="mt-2 max-w-xs text-xs leading-5 text-muted sm:text-right">
      {directionCount(impacts, "support")} ·{" "}
      {directionCount(impacts, "weaken")}
      {neither ? ` · ${neither} neutral or unclear` : ""}
    </p>
  );
}

function supersededNote(count: number) {
  return count === 1
    ? "1 judgment belongs to a replaced extraction and is not counted."
    : `${count} judgments belong to a replaced extraction and are not counted.`;
}

// From the redirect after a decomposition (the API does not store them). Only
// shown as text, and anyone can edit a URL, so it is capped.
function readUnmatched(value: string | string[] | undefined) {
  const names = typeof value === "string" ? [value] : (value ?? []);

  return names
    .map((name) => name.trim().slice(0, 120))
    .filter(Boolean)
    .slice(0, 10);
}

// Screen 2 of week-10.md §2.4: the draft's assumptions, read-only, with the
// title and the two buttons below them.
async function DraftReview({
  thesis,
  unmatchedNodeNames,
}: {
  thesis: ThesisDetailResponse;
  unmatchedNodeNames: string[];
}) {
  const capabilities = await fetchProviderCapabilities();
  const count = thesis.assumptions.length;

  return (
    <section className="mt-8 space-y-5">
      <div>
        <p className="eyebrow">Draft assumptions · {count}</p>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-muted">
          The model split your narrative into these assumptions. They cannot be
          edited one by one: change the title, decompose again, or confirm
          them as they are.
        </p>
      </div>

      {unmatchedNodeNames.length ? (
        <div className="rounded-2xl border border-source/25 bg-source/8 p-4 text-xs leading-6 text-source">
          The model also named nodes that are not on the node list:{" "}
          {unmatchedNodeNames.join(", ")}. The assumptions that named them were
          saved without a node.
        </div>
      ) : null}

      {count ? (
        <ol className="space-y-3">
          {thesis.assumptions.map((assumption, index) => (
            <li
              key={assumption.id}
              className="rounded-2xl border border-line bg-panel p-5 sm:p-6"
            >
              <p className="eyebrow">
                Assumption {index + 1} · Importance {assumption.importance}
              </p>
              <p className="mt-2 max-w-4xl text-base font-semibold leading-7">
                {assumption.description}
              </p>
              {assumption.related_node_id ? (
                <Link
                  href={`/nodes/${assumption.related_node_id}`}
                  className="mt-2 inline-block text-xs text-source hover:underline"
                >
                  {assumption.related_node_name ?? "Related node"} →
                </Link>
              ) : (
                <p className="mt-2 text-xs text-muted">
                  No supply-chain node matched
                </p>
              )}
            </li>
          ))}
        </ol>
      ) : (
        <div className="rounded-2xl border border-dashed border-missing/30 bg-missing/6 p-5 text-sm leading-6 text-missing">
          No assumptions yet: this draft has not been decomposed successfully.
        </div>
      )}

      {/* Keyed on the assumptions, so a new decomposition remounts the panel
          and its title field shows the title that was just saved. */}
      <ThesisConfirmPanel
        key={thesis.assumptions.map((assumption) => assumption.id).join("-")}
        thesisId={thesis.id}
        title={thesis.title}
        provider={capabilities.llm_provider}
        hasAssumptions={count > 0}
      />
    </section>
  );
}

// The mapping button of a confirmed thesis (week-10.md §2.5). The open run, if
// there is one, is read here, so a reloaded page continues it rather than
// asking the API to open a second one.
async function EvidenceMapping({ thesisId }: { thesisId: number }) {
  const [capabilities, runs] = await Promise.all([
    fetchProviderCapabilities(),
    fetchThesisRuns(thesisId),
  ]);
  const open = runs.items.find((run) => run.status === "running");

  return (
    <ThesisEvidenceMapping
      thesisId={thesisId}
      capabilities={capabilities}
      openRun={
        open
          ? {
              runId: open.id,
              done: open.totals.judged + open.totals.failed,
              total: open.totals.planned,
              failed: open.totals.failed,
            }
          : null
      }
    />
  );
}

// The run records below the evidence. The same request EvidenceMapping makes:
// Next memoizes identical GET fetches within one render, so it is sent once.
async function MappingRuns({ thesisId }: { thesisId: number }) {
  const runs = await fetchThesisRuns(thesisId);

  return <MappingRunList runs={runs.items} />;
}

export default async function ThesisDetailPage(
  props: PageProps<"/theses/[thesisId]">,
) {
  const { thesisId } = await props.params;
  if (!/^[1-9]\d*$/.test(thesisId)) notFound();
  const thesis = await fetchThesis(Number(thesisId));
  if (!thesis) notFound();
  const { unmatched } = await props.searchParams;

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
        {thesis.raw_narrative ? (
          <div className="mt-5 max-w-4xl">
            <p className="eyebrow">Your narrative</p>
            <p className="mt-2 whitespace-pre-line text-sm leading-7 text-muted">
              {thesis.raw_narrative}
            </p>
          </div>
        ) : (
          <p className="mt-4 max-w-4xl text-sm leading-7 text-muted">
            {thesis.description ?? "No thesis description persisted."}
          </p>
        )}
      </header>

      <div className="mt-6 rounded-2xl border border-missing/25 bg-missing/8 p-4 text-xs leading-6 text-missing">
        {thesis.boundary_note}
      </div>

      <div className="mt-4 rounded-2xl border border-source/25 bg-source/8 p-4 text-xs leading-6 text-source">
        Impacts on the hand-seeded sample thesis came from a mock provider
        fixture, not a model.
      </div>

      {thesis.status === "confirmed" ? (
        <EvidenceMapping thesisId={thesis.id} />
      ) : null}

      {thesis.status === "draft" ? (
        <DraftReview
          thesis={thesis}
          unmatchedNodeNames={readUnmatched(unmatched)}
        />
      ) : (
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
                <div className="flex shrink-0 flex-col sm:items-end">
                  <span
                    className={`semantic-chip ${evidenceClass(
                      assumption.evidence_state,
                    )}`}
                  >
                    {formatEnum(assumption.evidence_state)}
                  </span>
                  {assumption.impacts.length ? (
                    <DirectionCounts impacts={assumption.impacts} />
                  ) : null}
                </div>
              </div>

              {assumption.superseded_impact_count ? (
                <p className="mt-4 text-xs leading-5 text-muted">
                  {supersededNote(assumption.superseded_impact_count)}
                </p>
              ) : null}

              {assumption.evidence_gap ? (
                <div className="mt-6">
                  <EvidenceGap
                    gap={assumption.evidence_gap}
                    state={assumption.evidence_state}
                  />
                </div>
              ) : null}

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
                    No current judgment points to this assumption. Missing does
                    not mean weaken.
                    {assumption.evidence_gap
                      ? null
                      : " No completed mapping run has covered it yet."}
                  </p>
                </div>
              )}
            </article>
          ))}
        </section>
      )}

      {thesis.status === "confirmed" ? (
        <MappingRuns thesisId={thesis.id} />
      ) : null}
    </div>
  );
}
