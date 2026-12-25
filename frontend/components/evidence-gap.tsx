import { plural } from "@/components/workspace-ui";
import type {
  EvidenceGap as Gap,
  EvidenceState,
  StrategyScan,
} from "@/lib/api/workspace-contract";
import { formatStoredLocal } from "@/lib/stored-time";

// The channel names candidate_generation.py records, and agent_stage.py's
// one channel: the agent's accepted nominations.
const CHANNEL_LABELS: Record<string, string> = {
  node: "node",
  node_1hop: "one hop from the node",
  company: "company",
  semantic: "semantic",
  agent: "the agent",
};

function ScanLines({ scan }: { scan: StrategyScan }) {
  const channels = Object.entries(scan.channel_counts)
    .map(([channel, count]) => `${CHANNEL_LABELS[channel] ?? channel} ${count}`)
    .join(" · ");

  return (
    <li>
      <p className="font-mono text-[11px] text-ink">{scan.strategy}</p>
      <p className="mt-1">
        {plural(scan.candidates, "candidate")}
        {channels ? ` from ${channels}` : ""}
        {scan.dropped ? `; ${scan.dropped} more cut at the cap` : ""}.
      </p>
      <p>
        {scan.judged} judged in this run · {scan.skipped_existing} judged
        before · {scan.failed} failed.
      </p>
    </li>
  );
}

// Why an assumption has no evidence that points a way (week-10.md §2.6).
export function EvidenceGap({
  gap,
  state,
}: {
  gap: Gap;
  state: EvidenceState;
}) {
  const candidates = gap.scans.reduce((sum, scan) => sum + scan.candidates, 0);
  const failed = gap.scans.reduce((sum, scan) => sum + scan.failed, 0);

  return (
    <div className="rounded-2xl border border-line bg-canvas/60 p-4 text-xs leading-5 text-muted">
      <p className="eyebrow">How run #{gap.run_id} looked</p>
      <ul className="mt-3 space-y-3">
        {gap.scans.map((scan) => (
          <ScanLines key={scan.strategy} scan={scan} />
        ))}
      </ul>
      {state === "inconclusive_evidence" ? (
        <p className="mt-3">
          Every judgment is neutral or unclear: none points either way.
        </p>
      ) : null}
      {state === "missing_evidence" && candidates === 0 ? (
        <p className="mt-3">No signal came up as a candidate.</p>
      ) : null}
      {failed ? (
        <p className="mt-3">
          {plural(failed, "pair")} failed and stayed unjudged; the next run
          tries them again.
        </p>
      ) : null}
      <p className="mt-3">
        As of the run that ended {formatStoredLocal(gap.ended_at, "at a time not recorded")}. A signal extracted
        since then was not among its candidates.
      </p>
    </div>
  );
}
