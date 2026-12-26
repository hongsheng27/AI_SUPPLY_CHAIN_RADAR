// A thesis as its page draws it: for each assumption the judged signals, each
// with its document's date and the words around its quote.

import type {
  EvidenceGap,
  EvidenceState,
  GraphDistance,
  ImpactWeight,
  ThesisAssumption,
  ThesisImpact,
} from "@/lib/api/workspace-contract";
import type { Timeline } from "@/lib/timeline";
import { findQuote, type QuoteContext } from "@/lib/quotes";

export type Judgment = {
  id: number;
  signalId: number;
  // Neither also covers what the model called unclear.
  side: "for" | "against" | "neither";
  weight: ImpactWeight;
  distance: GraphDistance;
  reason: string | null;
  byAgent: boolean;
  summary: string;
  quote: string | null;
  // Null when the document does not have the quote word for word.
  context: QuoteContext | null;
  document: { id: number; title: string; published_at: string | null };
  company: { id: number; name: string } | null;
  node: { id: number; name: string } | null;
};

export type JudgedAssumption = {
  id: number;
  text: string;
  importance: ImpactWeight;
  state: EvidenceState;
  node: { id: number; name: string } | null;
  gap: EvidenceGap | null;
  replaced: number;
  judgments: Judgment[];
};

// The strategy name the API gives a pair that the agent nominated.
const AGENT_STRATEGY = "agent_v1";
const WEIGHTS: ImpactWeight[] = ["high", "medium", "low", "unknown"];

export function sideOf(impact: ThesisImpact["impact"]): Judgment["side"] {
  if (impact === "support") return "for";
  if (impact === "weaken") return "against";
  return "neither";
}

const named = (id: number | null, name: string | null) =>
  id !== null && name !== null ? { id, name } : null;

export function readAssumption(
  assumption: ThesisAssumption,
  documents: Map<
    number,
    { published_at: string | null; raw_text: string | null }
  >,
): JudgedAssumption {
  return {
    id: assumption.id,
    text: withoutPeriod(assumption.description),
    importance: assumption.importance,
    state: assumption.evidence_state,
    node: named(assumption.related_node_id, assumption.related_node_name),
    gap: assumption.evidence_gap,
    replaced: assumption.superseded_impact_count,
    // Heaviest first.
    judgments: assumption.impacts
      .map((impact): Judgment => {
        const { signal } = impact;
        const document = documents.get(signal.source_document_id);

        return {
          id: impact.id,
          signalId: impact.signal_id,
          side: sideOf(impact.impact),
          weight: impact.impact_weight,
          distance: impact.graph_distance,
          reason: impact.reason,
          byAgent: impact.found_by === AGENT_STRATEGY,
          summary: signal.summary,
          quote: signal.evidence_text,
          context: findQuote(document?.raw_text ?? null, signal.evidence_text),
          document: {
            id: signal.source_document_id,
            title: signal.source_title,
            published_at: document?.published_at ?? null,
          },
          company: named(signal.company_id, signal.company_name),
          node: named(signal.node_id, signal.node_name),
        };
      })
      .sort((a, b) => WEIGHTS.indexOf(a.weight) - WEIGHTS.indexOf(b.weight)),
  };
}

// What an assumption's judgments add up to. A state names which sides are
// present, not how many there are of each.
export const STATE_LABEL: Record<EvidenceState, string> = {
  supported_by_current_evidence: "Supported",
  challenged_by_current_evidence: "Challenged",
  mixed_evidence: "Mixed",
  inconclusive_evidence: "Inconclusive",
  missing_evidence: "No evidence yet",
};

export const WEIGHT_LABEL: Record<ImpactWeight, string> = {
  high: "High weight",
  medium: "Medium weight",
  low: "Low weight",
  unknown: "Weight not given",
};

// Titles and assumptions are stored as sentences and shown as headings.
export const withoutPeriod = (text: string) => text.replace(/\.$/, "");

export function countSides(judgments: { side: Judgment["side"] }[]) {
  const count = { for: 0, against: 0, neither: 0 };
  for (const { side } of judgments) count[side] += 1;
  return count;
}

// A judged signal in the week its document came out.
export type DrawnMark = {
  id: number;
  bin: number;
  side: "for" | "against";
  weight: ImpactWeight;
};

export type WeekCount = Record<DrawnMark["side"], number>;

export function countByWeek(marks: DrawnMark[], weeks: number) {
  const counts = Array.from({ length: weeks }, () => ({ for: 0, against: 0 }));
  for (const { bin, side } of marks) counts[bin][side] += 1;
  return counts;
}

// The drawn signals of one assumption, oldest first: only those that point one
// way and come from a document with a date have a place on the timeline.
export function drawnMarks(
  { judgments }: JudgedAssumption,
  timeline: Timeline | null,
): DrawnMark[] {
  if (!timeline) return [];

  return judgments
    .filter(
      ({ side, document }) =>
        side !== "neither" && timeline.binOf[document.id] !== undefined,
    )
    .sort(
      (a, b) =>
        (a.document.published_at ?? "").localeCompare(
          b.document.published_at ?? "",
        ) || a.id - b.id,
    )
    .map(({ id, side, weight, document }) => ({
      id,
      bin: timeline.binOf[document.id],
      side: side === "against" ? "against" : "for",
      weight,
    }));
}

export function countLatest(
  { judgments }: JudgedAssumption,
  timeline: Timeline | null,
) {
  const latest = timeline?.latest?.ids ?? [];
  return countSides(
    judgments.filter(({ document }) => latest.includes(document.id)),
  );
}

// Where to start reading: the assumption that the newest documents speak
// against most, or the first one when none does or two are equal.
export function firstToRead(
  assumptions: JudgedAssumption[],
  timeline: Timeline | null,
) {
  const against = assumptions.map(
    (assumption) => countLatest(assumption, timeline).against,
  );
  const most = Math.max(...against);
  const only = against.filter((count) => count === most).length === 1;
  return assumptions[most > 0 && only ? against.indexOf(most) : 0];
}

// The part of an address that opens one signal on a thesis page.
export function judgmentQuery(assumptionId: number, signalId?: number) {
  const signal = signalId === undefined ? "" : `&signal=${signalId}`;
  return `?assumption=${assumptionId}${signal}`;
}
