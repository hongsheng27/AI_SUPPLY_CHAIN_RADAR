import type { MappingRunSummary } from "@/lib/api/workspace-contract";

// The colours the source page gives its extraction runs.
function statusClass(status: string) {
  switch (status) {
    case "success":
      return "border-support/25 bg-support/8 text-support";
    case "failed":
      return "border-weaken/25 bg-weaken/8 text-weaken";
    case "running":
      return "border-source/25 bg-source/8 text-source";
    default:
      return "border-line bg-canvas text-muted";
  }
}

// The database stores the time without a zone, so it is shown as stored.
function formatStored(value: string | null) {
  return value ? value.slice(0, 16).replace("T", " ") : "not recorded";
}

function plural(count: number, word: string) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

function strategyLabel(name: string, params: Record<string, number>) {
  const parts = Object.entries(params).map(
    ([key, value]) => `${key.replaceAll("_", " ")} ${value}`,
  );

  return parts.length ? `${name} (${parts.join(" · ")})` : name;
}

// Where an open or closed run stands. A failed run's reason is its error.
function outcome(run: MappingRunSummary) {
  const { planned, judged, failed } = run.totals;

  if (run.status === "running") {
    return `Open: ${judged + failed} of ${planned} pairs done. The map button above continues it.`;
  }
  if (run.status !== "success") return null;

  const left = failed
    ? `; ${plural(failed, "pair")} failed and are left for the next run`
    : "";
  const changed = run.changed_count
    ? `It changed the evidence state of ${plural(run.changed_count, "assumption")}.`
    : "It changed no assumption's evidence state.";

  return `Closed after every planned pair was tried${left}. ${changed}`;
}

function Count({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-xl border border-line bg-canvas/55 p-3">
      <dt className="font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
        {label}
      </dt>
      <dd className="mt-1 text-xs font-semibold">{value}</dd>
    </div>
  );
}

function RunRecord({ run }: { run: MappingRunSummary }) {
  const prompts = Object.entries(run.prompt_version_ids).map(
    ([task, id]) => `${task} prompt ${id ? `#${id}` : "not recorded"}`,
  );
  const summary = outcome(run);

  return (
    <article className="rounded-3xl border border-line bg-panel p-6">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-muted">
              Run #{run.id}
            </span>
            <span
              className={`rounded-full border px-3 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.08em] ${statusClass(
                run.status,
              )}`}
            >
              {run.status === "running" ? "open" : run.status}
            </span>
          </div>
          <h3 className="mt-3 text-lg font-semibold">{run.model}</h3>
          <p className="mt-1 text-xs leading-5 text-muted">
            {Object.entries(run.strategies)
              .map(([name, params]) => strategyLabel(name, params))
              .join(" · ")}
            {prompts.length ? ` · ${prompts.join(" · ")}` : ""}
          </p>
        </div>

        <div className="font-mono text-xs leading-5 sm:text-right">
          <p>
            <span className="text-muted">Started </span>
            {formatStored(run.started_at)}
          </p>
          <p>
            <span className="text-muted">Ended </span>
            {run.status === "running"
              ? "still open"
              : formatStored(run.ended_at)}
          </p>
        </div>
      </header>

      <dl className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Count label="Planned pairs" value={run.totals.planned} />
        <Count label="Judged" value={run.totals.judged} />
        <Count label="Failed" value={run.totals.failed} />
        <Count
          label="Judged before, skipped"
          value={run.totals.skipped_existing}
        />
      </dl>

      {summary ? <p className="mt-5 text-sm leading-6">{summary}</p> : null}

      {run.error_message ? (
        <div className="mt-5 rounded-2xl border border-weaken/20 bg-weaken/6 p-4">
          <p className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-weaken">
            Why it stopped
          </p>
          <p className="mt-2 text-sm leading-6 text-weaken">
            {run.error_message}
          </p>
        </div>
      ) : null}
    </article>
  );
}

// Every mapping run of a thesis, newest first (week-10.md §2.6 "run 紀錄"):
// how each run went, not what the evidence is.
export function MappingRunList({ runs }: { runs: MappingRunSummary[] }) {
  return (
    <section className="mt-10 border-t border-line pt-8">
      <p className="eyebrow">Mapping runs · {runs.length}</p>
      <h2 className="mt-2 text-2xl font-semibold tracking-[-0.03em]">
        Run records
      </h2>
      <p className="mt-2 max-w-3xl text-sm leading-6 text-muted">
        Each run judges only the pairs no earlier run judged. Its judgments stay
        after it ends: the evidence above counts every current one, whichever
        run made it.
      </p>

      {runs.length ? (
        <div className="mt-5 space-y-4">
          {runs.map((run) => (
            <RunRecord key={run.id} run={run} />
          ))}
        </div>
      ) : (
        <div className="mt-5 rounded-2xl border border-dashed border-line p-5 text-sm leading-6 text-muted">
          No mapping run yet. The map button above opens the first one.
        </div>
      )}
    </section>
  );
}
