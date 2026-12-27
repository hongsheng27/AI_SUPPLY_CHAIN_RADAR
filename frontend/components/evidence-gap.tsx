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
  node: "on the same step",
  node_1hop: "one step away",
  company: "about its companies",
  semantic: "close in meaning",
  agent: "found by the agent",
};

function ScanLine({ scan }: { scan: StrategyScan }) {
  const channels = Object.entries(scan.channel_counts)
    .map(([channel, count]) => `${count} ${CHANNEL_LABELS[channel] ?? channel}`)
    .join(", ");

  return (
    <li>
      {plural(scan.candidates, "signal")} considered
      {channels ? ` (${channels})` : ""}
      {scan.dropped ? `, ${scan.dropped} more left out at the limit` : ""}:{" "}
      {scan.judged} judged in this run, {scan.skipped_existing} before,{" "}
      {scan.failed} failed. Search: {scan.strategy}.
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
  const failed = gap.scans.reduce((sum, scan) => sum + scan.failed, 0);

  return (
    <section className="wrap py-7">
      <h2 className="heading">What the last run looked at</h2>
      <ul className="mt-3 max-w-3xl space-y-2">
        {gap.scans.map((scan) => (
          <ScanLine key={scan.strategy} scan={scan} />
        ))}
      </ul>
      <p className="mt-3 max-w-3xl text-[0.9375rem] text-muted">
        {state === "inconclusive_evidence"
          ? "Every signal it judged speaks neither for nor against. "
          : ""}
        {failed ? "The next run tries the failed pairs again. " : ""}
        Run {gap.run_id} ended{" "}
        {formatStoredLocal(gap.ended_at, "at a time that was not recorded")}.
        Signals added since then wait for the next one.
      </p>
    </section>
  );
}
