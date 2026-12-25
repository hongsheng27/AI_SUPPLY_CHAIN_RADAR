import Link from "next/link";

import { EvidenceGap } from "@/components/evidence-gap";
import type { TodayChange } from "@/components/thesis-today";
import {
  formatEnum,
  plural,
  TraceableSignalCard,
} from "@/components/workspace-ui";
import type {
  EvidenceState,
  ImpactWeight,
  ThesisAssumption,
  ThesisImpact,
} from "@/lib/api/workspace-contract";

// Short names for the row; the full state name is the chip's tooltip.
export const STATE_LABEL: Record<EvidenceState, string> = {
  supported_by_current_evidence: "Supported",
  challenged_by_current_evidence: "Challenged",
  mixed_evidence: "Mixed",
  inconclusive_evidence: "Inconclusive",
  missing_evidence: "Missing",
};

export const STATE_ORDER: EvidenceState[] = [
  "supported_by_current_evidence",
  "challenged_by_current_evidence",
  "mixed_evidence",
  "inconclusive_evidence",
  "missing_evidence",
];

export function evidenceClass(state: EvidenceState) {
  if (state === "supported_by_current_evidence")
    return "semantic-chip--support";
  if (state === "challenged_by_current_evidence")
    return "semantic-chip--weaken";
  if (state === "mixed_evidence") return "semantic-chip--mixed";
  if (state === "inconclusive_evidence") return "semantic-chip--neutral";
  return "semantic-chip--missing";
}

const WEIGHTS: ImpactWeight[] = ["high", "medium", "low", "unknown"];

function byWeight(impacts: ThesisImpact[]) {
  return [...impacts].sort(
    (a, b) =>
      WEIGHTS.indexOf(a.impact_weight) - WEIGHTS.indexOf(b.impact_weight),
  );
}

function split(impacts: ThesisImpact[]) {
  return {
    support: byWeight(impacts.filter((impact) => impact.impact === "support")),
    weaken: byWeight(impacts.filter((impact) => impact.impact === "weaken")),
    other: byWeight(
      impacts.filter(
        (impact) => impact.impact !== "support" && impact.impact !== "weaken",
      ),
    ),
  };
}

function weightBreakdown(impacts: ThesisImpact[]) {
  return WEIGHTS.map((weight) => ({
    weight,
    count: impacts.filter((impact) => impact.impact_weight === weight).length,
  }))
    .filter(({ count }) => count > 0)
    .map(({ weight, count }) => `${weight} ${count}`)
    .join(" · ");
}

function Chevron() {
  return (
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
  );
}

// One bar per row: how many judgments point each way. A state names which
// directions are present, not how many (week-10.md §2.1), so the counts sit
// beside it instead of being folded into it.
function DirectionBar({ impacts }: { impacts: ThesisImpact[] }) {
  const { support, weaken, other } = split(impacts);
  const total = impacts.length;

  if (!total) {
    return <p className="text-xs text-muted">No judgments</p>;
  }

  const width = (count: number) => `${(count / total) * 100}%`;

  return (
    <div>
      <div
        className="flex h-2 w-full overflow-hidden rounded-full bg-line/60"
        role="img"
        aria-label={`${support.length} support, ${weaken.length} weaken, ${other.length} neutral or unclear`}
      >
        <span className="bg-support" style={{ width: width(support.length) }} />
        <span className="bg-weaken" style={{ width: width(weaken.length) }} />
        <span className="bg-muted/30" style={{ width: width(other.length) }} />
      </div>
      <p className="mt-1.5 font-mono text-[10px] tracking-[0.04em] text-muted">
        <span className="text-support">{support.length} support</span>
        {" · "}
        <span className="text-weaken">{weaken.length} weaken</span>
        {other.length ? ` · ${other.length} other` : ""}
      </p>
    </div>
  );
}

function TodayTag({ change }: { change: TodayChange }) {
  if (change === "all_changed") {
    return (
      <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-source">
        Changed today
      </span>
    );
  }
  if (change === "unchanged") {
    return (
      <span className="font-mono text-[10px] uppercase tracking-[0.08em] text-muted">
        No change today
      </span>
    );
  }
  return null;
}

// The strategy that proposed a pair (found_by, read from the runs' ledgers).
const AGENT_STRATEGY = "agent_v1";
const FOUND_BY_LABEL: Record<string, string> = {
  retrieval_v1: "retrieval",
  retrieval_v2: "retrieval",
  [AGENT_STRATEGY]: "agent",
};

function ImpactItem({ impact }: { impact: ThesisImpact }) {
  return (
    <li className="rounded-xl border border-line bg-canvas/40 p-4">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[10px] uppercase tracking-[0.08em] text-muted">
        <span className="font-semibold text-ink">
          weight · {impact.impact_weight}
        </span>
        <span>graph · {formatEnum(impact.graph_distance)}</span>
        {impact.confidence_level ? (
          <span>confidence · {impact.confidence_level}</span>
        ) : null}
        {impact.found_by ? (
          <span
            className={
              impact.found_by === AGENT_STRATEGY
                ? "font-semibold text-source"
                : undefined
            }
          >
            found by · {FOUND_BY_LABEL[impact.found_by] ?? impact.found_by}
          </span>
        ) : null}
      </div>
      {impact.reason ? (
        <p className="mt-2 text-sm leading-6">{impact.reason}</p>
      ) : null}
      <details className="group/signal mt-2">
        <summary className="flex cursor-pointer list-none items-center gap-1.5 text-xs text-source hover:underline [&::-webkit-details-marker]:hidden">
          <svg
            viewBox="0 0 16 16"
            aria-hidden="true"
            className="size-3 shrink-0 transition-transform group-open/signal:rotate-90"
          >
            <path
              d="M6 3.5 10.5 8 6 12.5"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinecap="round"
            />
          </svg>
          <span className="truncate">Signal · {impact.signal.source_title}</span>
        </summary>
        <div className="mt-3">
          <TraceableSignalCard signal={impact.signal} />
        </div>
      </details>
    </li>
  );
}

// One direction's judgments, heaviest first. The first `preview` are listed;
// the rest wait behind a toggle, so 60 supports do not bury one weaken.
function ImpactGroup({
  title,
  tone,
  impacts,
  preview,
}: {
  title: string;
  tone: string;
  impacts: ThesisImpact[];
  preview: number;
}) {
  if (!impacts.length) return null;

  const shown = impacts.slice(0, preview);
  const rest = impacts.slice(preview);
  // Counted here as well, since a pair the agent found may sit behind the toggle.
  const byAgent = impacts.filter(
    (impact) => impact.found_by === AGENT_STRATEGY,
  ).length;

  return (
    <div>
      <p className={`font-mono text-[11px] font-semibold uppercase tracking-[0.1em] ${tone}`}>
        {title} · {impacts.length}
        <span className="ml-2 font-normal normal-case tracking-normal text-muted">
          {weightBreakdown(impacts)}
        </span>
        {byAgent ? (
          <span className="ml-2 font-normal normal-case tracking-normal text-source">
            · {byAgent} found by the agent
          </span>
        ) : null}
      </p>
      {shown.length ? (
        <ul className="mt-3 space-y-2">
          {shown.map((impact) => (
            <ImpactItem key={impact.id} impact={impact} />
          ))}
        </ul>
      ) : null}
      {rest.length ? (
        <details className="group/more mt-2">
          <summary className="cursor-pointer list-none text-xs font-semibold text-source hover:underline [&::-webkit-details-marker]:hidden">
            <span className="group-open/more:hidden">
              Show {shown.length ? "the other " : ""}
              {rest.length}
            </span>
            <span className="hidden group-open/more:inline">Hide</span>
          </summary>
          <ul className="mt-2 space-y-2">
            {rest.map((impact) => (
              <ImpactItem key={impact.id} impact={impact} />
            ))}
          </ul>
        </details>
      ) : null}
    </div>
  );
}

function AssumptionRow({
  assumption,
  index,
  change,
}: {
  assumption: ThesisAssumption;
  index: number;
  change: TodayChange;
}) {
  const { support, weaken, other } = split(assumption.impacts);

  return (
    <li>
      <details className="group rounded-2xl border border-line bg-panel transition open:border-ink/20 open:shadow-sm">
        <summary className="grid cursor-pointer list-none grid-cols-[40px_minmax(0,1fr)] gap-x-4 gap-y-3 p-5 hover:bg-canvas/40 lg:grid-cols-[40px_minmax(0,1fr)_110px_240px_120px] lg:items-center [&::-webkit-details-marker]:hidden">
          <div className="flex items-center gap-2 self-start pt-0.5 lg:self-center lg:pt-0">
            <Chevron />
            <span className="font-mono text-xs font-semibold text-muted">
              {index + 1}
            </span>
          </div>
          <div className="min-w-0">
            <p className="line-clamp-2 text-sm font-semibold leading-6 group-open:line-clamp-none">
              {assumption.description}
            </p>
            <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.08em] text-muted">
              Importance · {assumption.importance}
            </p>
          </div>
          <div className="col-start-2 lg:col-start-auto">
            <span
              title={formatEnum(assumption.evidence_state)}
              className={`semantic-chip ${evidenceClass(assumption.evidence_state)}`}
            >
              {STATE_LABEL[assumption.evidence_state]}
            </span>
          </div>
          <div className="col-start-2 lg:col-start-auto">
            <DirectionBar impacts={assumption.impacts} />
          </div>
          <div className="col-start-2 lg:col-start-auto lg:text-right">
            <TodayTag change={change} />
          </div>
        </summary>

        <div className="space-y-6 border-t border-line px-5 pb-6 pt-5 lg:pl-14">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
            {assumption.related_node_id ? (
              <Link
                href={`/nodes/${assumption.related_node_id}`}
                className="text-source hover:underline"
              >
                Node · {assumption.related_node_name ?? "Related node"} →
              </Link>
            ) : (
              <span>No supply-chain node matched</span>
            )}
            {assumption.superseded_impact_count ? (
              <span>
                {plural(assumption.superseded_impact_count, "judgment")} from a
                replaced extraction, not counted
              </span>
            ) : null}
          </div>

          {assumption.evidence_gap ? (
            <EvidenceGap
              gap={assumption.evidence_gap}
              state={assumption.evidence_state}
            />
          ) : null}

          {assumption.impacts.length ? (
            <>
              <ImpactGroup
                title="Weaken"
                tone="text-weaken"
                impacts={weaken}
                preview={weaken.length}
              />
              <ImpactGroup
                title="Support"
                tone="text-support"
                impacts={support}
                preview={5}
              />
              <ImpactGroup
                title="Neutral or unclear"
                tone="text-muted"
                impacts={other}
                preview={0}
              />
            </>
          ) : (
            <div className="rounded-xl border border-dashed border-missing/30 bg-missing/6 p-4 text-xs leading-5 text-muted">
              <span className="font-semibold text-missing">
                Missing evidence.
              </span>{" "}
              No current judgment points to this assumption. Missing does not
              mean weaken.
              {assumption.evidence_gap
                ? null
                : " No completed mapping run has covered it yet."}
            </div>
          )}
        </div>
      </details>
    </li>
  );
}

// The confirmed thesis's assumptions: one row each with its state, the
// direction counts and today's change; a row opens to its judgments.
export function ThesisAssumptionList({
  assumptions,
  change,
}: {
  assumptions: ThesisAssumption[];
  change: TodayChange;
}) {
  const counts = STATE_ORDER.map((state) => ({
    state,
    count: assumptions.filter((a) => a.evidence_state === state).length,
  })).filter(({ count }) => count > 0);

  return (
    <section className="mt-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">Assumptions · {assumptions.length}</p>
          <p className="mt-2 text-sm text-muted">
            Open a row to read its judgments and their signals.
          </p>
          <p className="mt-1 text-sm text-muted">
            A model made these judgments, and it gives a direction too easily.
            Treat them as leads to check.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {counts.map(({ state, count }) => (
            <span
              key={state}
              className={`semantic-chip ${evidenceClass(state)}`}
            >
              {STATE_LABEL[state]} · {count}
            </span>
          ))}
        </div>
      </div>

      <div className="mt-4 hidden grid-cols-[40px_minmax(0,1fr)_110px_240px_120px] gap-x-4 px-5 font-mono text-[9px] uppercase tracking-[0.12em] text-muted lg:grid">
        <span>#</span>
        <span>Assumption</span>
        <span>State</span>
        <span>Direction</span>
        <span className="text-right">Today</span>
      </div>

      {assumptions.length ? (
        <ol className="mt-2 space-y-2">
          {assumptions.map((assumption, index) => (
            <AssumptionRow
              key={assumption.id}
              assumption={assumption}
              index={index}
              change={change}
            />
          ))}
        </ol>
      ) : (
        <div className="mt-3 rounded-2xl border border-dashed border-missing/30 bg-missing/6 p-5 text-sm text-missing">
          This thesis has no assumptions.
        </div>
      )}
    </section>
  );
}
