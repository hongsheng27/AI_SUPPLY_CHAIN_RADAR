import type {
  EvidenceGap as Gap,
  EvidenceState,
  StrategyScan,
} from "@/lib/api/workspace-contract";

// The channel names candidate_generation.py records.
const CHANNEL_LABELS: Record<string, string> = {
  node: "node",
  node_1hop: "one hop from the node",
  company: "company",
  semantic: "semantic",
};

function plural(count: number, word: string) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

// The database stores the time without a zone, so it is shown as stored.
function formatEnded(value: string | null) {
  return value ? value.slice(0, 16).replace("T", " ") : "time not recorded";
}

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
        As of the run that ended {formatEnded(gap.ended_at)}. A signal extracted
        since then was not among its candidates.
      </p>
    </div>
  );
}
