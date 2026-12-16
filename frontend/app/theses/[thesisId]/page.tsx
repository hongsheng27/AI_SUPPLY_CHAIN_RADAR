import Link from "next/link";
import { notFound } from "next/navigation";

import { MappingRunList } from "@/components/mapping-run-list";
import { ThesisAssumptionList } from "@/components/thesis-assumption-list";
import { ThesisConfirmPanel } from "@/components/thesis-confirm-panel";
import { ThesisEvidenceMapping } from "@/components/thesis-evidence-mapping";
import { ThesisToday, todayChange } from "@/components/thesis-today";
import {
  fetchProviderCapabilities,
  fetchThesis,
  fetchThesisRuns,
} from "@/lib/api/workspace";
import type { ThesisDetailResponse } from "@/lib/api/workspace-contract";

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

// A collapsible block below the assumptions: the summary line is all that
// shows until it is opened.
function Fold({
  title,
  note,
  open = false,
  children,
}: {
  title: string;
  note?: string;
  open?: boolean;
  children: React.ReactNode;
}) {
  return (
    <details
      open={open}
      className="group mt-4 rounded-2xl border border-line bg-panel [&>section]:mx-5 [&>section]:mb-5 [&>section]:mt-0 [&>section]:rounded-none [&>section]:border-0 [&>section]:border-t [&>section]:bg-transparent [&>section]:px-0 [&>section]:pb-0 [&>section]:pt-5"
    >
      <summary className="flex cursor-pointer list-none items-center gap-3 p-5 hover:bg-canvas/40 [&::-webkit-details-marker]:hidden">
        <svg
          viewBox="0 0 16 16"
          aria-hidden="true"
          className="size-3.5 shrink-0 text-muted transition-transform group-open:rotate-90"
        >
          <path
            d="M6 3.5 10.5 8 6 12.5"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
        <span className="text-sm font-semibold">{title}</span>
        {note ? <span className="text-xs text-muted">{note}</span> : null}
      </summary>
      {children}
    </details>
  );
}

// A confirmed thesis (week-10.md §2.5, §2.6), top to bottom: what changed
// today, one row per assumption, then the map button and the run records,
// both folded. The open run, if there is one, is read here, so a reloaded page
// continues it rather than asking the API to open a second one; its fold
// starts open so the continue button is in sight.
async function ConfirmedView({ thesis }: { thesis: ThesisDetailResponse }) {
  const [capabilities, runs] = await Promise.all([
    fetchProviderCapabilities(),
    fetchThesisRuns(thesis.id),
  ]);
  const now = new Date();
  const open = runs.items.find((run) => run.status === "running");
  const change = todayChange(runs.items, thesis.assumptions.length, now);

  return (
    <>
      <ThesisToday
        runs={runs.items}
        assumptionCount={thesis.assumptions.length}
        now={now}
      />

      <ThesisAssumptionList assumptions={thesis.assumptions} change={change} />

      <div className="mt-8">
        <Fold
          title="Map evidence"
          note={
            open
              ? `Run #${open.id} is open`
              : `Judge new candidate signals · ${capabilities.llm_provider}`
          }
          open={Boolean(open)}
        >
          <ThesisEvidenceMapping
            thesisId={thesis.id}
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
        </Fold>
        <Fold
          title={`Mapping runs · ${runs.items.length}`}
          note="How each run went, not what the evidence is"
        >
          <MappingRunList runs={runs.items} />
        </Fold>
      </div>
    </>
  );
}

export default async function ThesisDetailPage(
  props: PageProps<"/theses/[thesisId]">,
) {
  const { thesisId } = await props.params;
  if (!/^[1-9]\d*$/.test(thesisId)) notFound();
  const thesis = await fetchThesis(Number(thesisId));
  if (!thesis) notFound();
  const { unmatched } = await props.searchParams;
  const narrative = thesis.raw_narrative ?? thesis.description;

  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <Link href="/theses" className="eyebrow hover:text-ink">
        ← Back to theses
      </Link>
      <header className="mt-7 border-b border-line pb-6">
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
        <h1 className="mt-4 max-w-5xl text-3xl font-semibold leading-tight tracking-[-0.04em] sm:text-4xl">
          {thesis.title}
        </h1>
        {narrative ? (
          <details className="group mt-4 max-w-4xl">
            <summary className="cursor-pointer list-none text-xs font-semibold text-source hover:underline [&::-webkit-details-marker]:hidden">
              <span className="group-open:hidden">
                {thesis.raw_narrative ? "Show your narrative" : "Show description"}
              </span>
              <span className="hidden group-open:inline">Hide</span>
            </summary>
            <p className="mt-3 whitespace-pre-line text-sm leading-7 text-muted">
              {narrative}
            </p>
          </details>
        ) : null}
        <p className="mt-4 max-w-4xl text-xs leading-5 text-missing">
          {thesis.boundary_note}
        </p>
      </header>

      {thesis.status === "draft" ? (
        <DraftReview
          thesis={thesis}
          unmatchedNodeNames={readUnmatched(unmatched)}
        />
      ) : thesis.status === "confirmed" ? (
        <ConfirmedView thesis={thesis} />
      ) : (
        <ThesisAssumptionList
          assumptions={thesis.assumptions}
          change="no_run"
        />
      )}
    </div>
  );
}
