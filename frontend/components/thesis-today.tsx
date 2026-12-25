import { plural } from "@/components/workspace-ui";
import type { MappingRunSummary } from "@/lib/api/workspace-contract";
import {
  formatLocalDay,
  formatStoredLocal,
  formatStoredTime,
  isSameLocalDay,
} from "@/lib/stored-time";

// What today's runs say about each assumption's state. The run list keeps how
// many assumptions a run changed, not which ones, so a row can be marked only
// when the count settles it: no run changed any, or one run changed them all.
export type TodayChange = "no_run" | "unchanged" | "all_changed" | "some_changed";

export function todayChange(
  runs: MappingRunSummary[],
  assumptionCount: number,
  now: Date,
): TodayChange {
  const closedToday = runs.filter(
    (run) => run.status === "success" && isSameLocalDay(run.ended_at, now),
  );

  if (!closedToday.length) return "no_run";
  if (closedToday.every((run) => !run.changed_count)) return "unchanged";
  if (
    assumptionCount > 0 &&
    closedToday.some((run) => run.changed_count === assumptionCount)
  ) {
    return "all_changed";
  }
  return "some_changed";
}

function Line({
  tone,
  children,
}: {
  tone: "support" | "source" | "muted" | "weaken" | "missing";
  children: React.ReactNode;
}) {
  const dot = {
    support: "bg-support",
    source: "bg-source",
    muted: "bg-muted/50",
    weaken: "bg-weaken",
    missing: "bg-missing",
  }[tone];

  return (
    <li className="flex items-start gap-3 text-sm leading-6">
      <span className={`mt-2.5 size-1.5 shrink-0 rounded-full ${dot}`} />
      <span>{children}</span>
    </li>
  );
}

// The "has anything changed today" panel at the top of a confirmed thesis.
// Only states what the run records say; it never reads a verdict into them.
export function ThesisToday({
  runs,
  assumptionCount,
  now,
}: {
  runs: MappingRunSummary[];
  assumptionCount: number;
  now: Date;
}) {
  const today = runs.filter(
    (run) =>
      isSameLocalDay(run.ended_at, now) || isSameLocalDay(run.started_at, now),
  );
  const closedToday = today.filter((run) => run.status === "success");
  const failedToday = today.filter((run) => run.status === "failed");
  const open = runs.find((run) => run.status === "running");
  const lastClosed = runs.find((run) => run.status === "success");
  const change = todayChange(runs, assumptionCount, now);
  // Several runs can change the same assumption, so the sum is an upper bound.
  const changedSum = closedToday.reduce(
    (sum, run) => sum + (run.changed_count ?? 0),
    0,
  );

  return (
    <section className="mt-8 rounded-3xl border border-line bg-panel p-6 sm:p-7">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <p className="eyebrow">Today · {formatLocalDay(now)}</p>
        {change === "no_run" ? (
          <span className="semantic-chip semantic-chip--neutral">
            No mapping run today
          </span>
        ) : change === "unchanged" ? (
          <span className="semantic-chip semantic-chip--neutral">
            No state changed
          </span>
        ) : (
          <span className="semantic-chip semantic-chip--source">
            {change === "all_changed"
              ? `All ${assumptionCount} states changed`
              : "Some states changed"}
          </span>
        )}
      </div>

      <ul className="mt-4 space-y-1.5">
        {closedToday.map((run) => (
          <Line key={run.id} tone="support">
            Run #{run.id} closed at {formatStoredTime(run.ended_at)}:{" "}
            {plural(run.totals.judged, "pair")} judged
            {run.totals.failed ? `, ${run.totals.failed} failed` : ""}.{" "}
            {run.changed_count
              ? `It changed the evidence state of ${plural(run.changed_count, "assumption")}.`
              : "It changed no assumption's evidence state."}
          </Line>
        ))}

        {change === "some_changed" ? (
          <Line tone="muted">
            {closedToday.length > 1
              ? `Up to ${plural(changedSum, "state")} changed across today's runs. `
              : ""}
            The run record keeps how many changed, not which ones, so the rows
            below are not marked.
          </Line>
        ) : null}

        {failedToday.map((run) => (
          <Line key={run.id} tone="weaken">
            Run #{run.id} failed
            {run.error_message ? `: ${run.error_message}` : "."}
          </Line>
        ))}

        {open ? (
          <Line tone="source">
            Run #{open.id} is open:{" "}
            {open.totals.judged + open.totals.failed} of {open.totals.planned}{" "}
            pairs done. Continue it from &ldquo;Map evidence&rdquo; below.
          </Line>
        ) : null}

        {change === "no_run" && !open ? (
          <Line tone="muted">
            {lastClosed
              ? `The states below are as of run #${lastClosed.id}, closed ${formatStoredLocal(lastClosed.ended_at)}. Signals extracted since then are not judged until the next run.`
              : "No mapping run has closed yet, so every assumption is still missing evidence."}
          </Line>
        ) : null}
      </ul>
    </section>
  );
}
