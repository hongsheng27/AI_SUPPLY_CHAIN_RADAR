import Link from "next/link";

import {
  evidenceClass,
  STATE_LABEL,
  STATE_ORDER,
} from "@/components/thesis-assumption-list";
import { plural } from "@/components/workspace-ui";
import {
  fetchTheses,
  fetchThesis,
  fetchThesisRuns,
} from "@/lib/api/workspace";
import type {
  EvidenceState,
  MappingRunSummary,
  ThesisDetailResponse,
} from "@/lib/api/workspace-contract";
import { formatStoredLocal } from "@/lib/stored-time";

// One square per assumption, coloured by its state, so a thesis reads at a
// glance without being folded into a single thesis-level state.
const SQUARE: Record<EvidenceState, string> = {
  supported_by_current_evidence: "bg-support",
  challenged_by_current_evidence: "bg-weaken",
  mixed_evidence: "bg-ink/70",
  inconclusive_evidence: "bg-muted/35",
  missing_evidence: "border border-dashed border-missing/70 bg-missing/10",
};

// The latest run, read from the thesis's run list (newest first).
function runLine(runs: MappingRunSummary[]) {
  const open = runs.find((run) => run.status === "running");
  if (open) {
    const done = open.totals.judged + open.totals.failed;
    return `Run #${open.id} is open: ${done} of ${open.totals.planned} pairs done.`;
  }

  const closed = runs.find((run) => run.status === "success");
  const failed = runs[0]?.status === "failed" ? runs[0] : null;
  const failedNote = failed ? ` Run #${failed.id} failed after it.` : "";

  if (!closed) {
    return failed
      ? `No run has closed yet; run #${failed.id} failed.`
      : "No mapping run yet.";
  }

  const changed = closed.changed_count
    ? `changed ${plural(closed.changed_count, "state")}`
    : "changed no state";

  return `Last run #${closed.id} closed ${formatStoredLocal(closed.ended_at)} and ${changed}.${failedNote}`;
}

function ThesisCard({
  thesis,
  runs,
}: {
  thesis: ThesisDetailResponse;
  runs: MappingRunSummary[];
}) {
  const counts = STATE_ORDER.map((state) => ({
    state,
    count: thesis.assumptions.filter(
      (assumption) => assumption.evidence_state === state,
    ).length,
  })).filter(({ count }) => count > 0);

  return (
    <Link
      href={`/theses/${thesis.id}`}
      className="block rounded-2xl border border-line bg-canvas/40 p-5 transition hover:border-ink/25 hover:bg-white/60"
    >
      <div className="flex items-start justify-between gap-4">
        <p className="line-clamp-2 font-semibold leading-6">{thesis.title}</p>
        <span className="text-muted">→</span>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-3">
        <div
          className="flex flex-wrap gap-1"
          role="img"
          aria-label={counts
            .map(({ state, count }) => `${count} ${STATE_LABEL[state]}`)
            .join(", ")}
        >
          {thesis.assumptions.map((assumption, index) => (
            <span
              key={assumption.id}
              title={`Assumption ${index + 1} · ${STATE_LABEL[assumption.evidence_state]}`}
              className={`size-4 rounded-[4px] ${SQUARE[assumption.evidence_state]}`}
            />
          ))}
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

      <p className="mt-3 text-xs leading-5 text-muted">
        {plural(thesis.assumptions.length, "assumption")} · {runLine(runs)}
      </p>
    </Link>
  );
}

// The dashboard's thesis block: every confirmed thesis with how many of its
// assumptions sit in each evidence state and what its latest run did. It
// reads the same thesis and run endpoints as the thesis page, so the states
// match that page exactly. Drafts are counted, not listed.
export async function ThesisOverview() {
  const list = await fetchTheses();
  const confirmed = list.items.filter((item) => item.status === "confirmed");
  const drafts = list.items.filter((item) => item.status === "draft").length;
  const loaded = await Promise.all(
    confirmed.map(async (item) => {
      const [thesis, runs] = await Promise.all([
        fetchThesis(item.id),
        fetchThesisRuns(item.id),
      ]);
      return thesis ? { thesis, runs: runs.items } : null;
    }),
  );
  const theses = loaded.filter((entry) => entry !== null);

  return (
    <div className="rounded-3xl border border-line bg-panel p-6">
      <div className="flex items-end justify-between gap-4 border-b border-line pb-5">
        <div>
          <p className="eyebrow">Tracked theses</p>
          <h2 className="mt-2 text-2xl font-semibold">
            Assumption evidence by thesis
          </h2>
          <p className="mt-2 text-xs leading-5 text-muted">
            One square per assumption. States are per assumption; there is no
            thesis-level verdict.
          </p>
        </div>
        <Link
          href="/theses"
          className="shrink-0 text-xs font-semibold text-source"
        >
          All theses →
        </Link>
      </div>

      {theses.length ? (
        <div className="mt-5 space-y-3">
          {theses.map(({ thesis, runs }) => (
            <ThesisCard key={thesis.id} thesis={thesis} runs={runs} />
          ))}
        </div>
      ) : (
        <div className="mt-5 rounded-2xl border border-dashed border-line p-6 text-sm text-muted">
          No confirmed thesis yet.{" "}
          <Link href="/theses/new" className="font-semibold text-source">
            Start one →
          </Link>
        </div>
      )}

      {drafts ? (
        <p className="mt-4 text-xs text-muted">
          {drafts === 1 ? "1 draft thesis" : `${drafts} draft theses`} not
          shown until confirmed.
        </p>
      ) : null}
    </div>
  );
}
