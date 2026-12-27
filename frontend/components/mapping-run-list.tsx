import { plural } from "@/components/workspace-ui";
import type { MappingRunSummary } from "@/lib/api/workspace-contract";
import { formatStoredLocal } from "@/lib/stored-time";

function strategyLabel(name: string, params: Record<string, number>) {
  const parts = Object.entries(params).map(
    ([key, value]) => `${key.replaceAll("_", " ")} ${value}`,
  );
  return parts.length ? `${name} (${parts.join(", ")})` : name;
}

function changedLine(count: number | null) {
  return count
    ? `${plural(count, "assumption")} changed`
    : "no assumption changed";
}

// When the evidence was last judged, and whether a run has failed since.
export function LastJudged({ runs }: { runs: MappingRunSummary[] }) {
  const closed = runs.find((run) => run.status === "success");
  const failed = runs[0]?.status === "failed" ? runs[0] : null;

  return (
    <p className="text-muted">
      {closed
        ? `Last judged ${formatStoredLocal(closed.ended_at)}. Signals added since then wait for the next run.`
        : "Nothing has been judged yet."}
      {failed
        ? ` Run ${failed.id} failed${failed.error_message ? `: ${failed.error_message}` : "."}`
        : ""}
    </p>
  );
}

function outcome({ status, totals, changed_count }: MappingRunSummary) {
  if (status === "running") {
    return `Not finished: ${totals.judged + totals.failed} of ${plural(totals.planned, "pair")} done.`;
  }
  if (status === "success") return `Finished, ${changedLine(changed_count)}.`;
  return status === "failed" ? "Failed." : "Cancelled.";
}

function RunRecord({ run }: { run: MappingRunSummary }) {
  const { totals } = run;
  const strategies = Object.entries(run.strategies).map(([name, params]) =>
    strategyLabel(name, params),
  );
  const prompts = Object.entries(run.prompt_version_ids).map(
    ([task, id]) => `${task} prompt ${id ?? "not recorded"}`,
  );

  return (
    <li className="grid gap-x-10 gap-y-1 border-t border-line py-4 md:grid-cols-[11rem_minmax(0,1fr)]">
      <div>
        <p className="font-bold">Run {run.id}</p>
        <p className="text-[0.9375rem] text-muted">
          {formatStoredLocal(run.started_at)}
        </p>
      </div>
      <div>
        <p>
          {outcome(run)} {totals.judged} judged, {totals.failed} failed,{" "}
          {totals.skipped_existing} already judged before.
        </p>
        <p className="text-[0.9375rem] text-muted">
          {[run.model, ...strategies, ...prompts].join(", ")}
        </p>
        {run.error_message ? (
          <p className="notice notice-against mt-2">{run.error_message}</p>
        ) : null}
      </div>
    </li>
  );
}

// Every mapping run of a thesis, newest first (week-10.md §2.6): how each run
// went, not what the evidence is.
export function MappingRunList({ runs }: { runs: MappingRunSummary[] }) {
  if (!runs.length) return null;

  return (
    <div className="wrap">
      <details className="border-t border-line py-4">
        <summary className="flex min-h-11 items-center font-semibold">
          <span className="link">
            {plural(runs.length, "run")} so far, and how each one went
          </span>
        </summary>
        <p className="max-w-3xl py-3 text-muted">
          Each run judges only the pairs that no run judged before. The page
          above counts all of them together.
        </p>
        <ul>
          {runs.map((run) => (
            <RunRecord key={run.id} run={run} />
          ))}
        </ul>
      </details>
    </div>
  );
}
