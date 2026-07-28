import Link from "next/link";

import { TraceableSignalCard } from "@/components/workspace-ui";
import { fetchDashboard } from "@/lib/api/workspace";

const workspaces = [
  ["/sources", "SRC", "Source workspace"],
  ["/companies", "CMP", "Company graph"],
  ["/nodes", "NOD", "Supply-chain nodes"],
  ["/graph", "3D", "Graph Explorer"],
  ["/ask", "ASK", "Ask with evidence"],
  ["/evaluation", "EVAL", "Evaluation"],
  ["/theses", "THS", "Thesis evidence"],
  ["/reports", "RPT", "Weekly reports"],
];

export default async function Home() {
  const dashboard = await fetchDashboard();
  const stats = [
    ["Sources", dashboard.source_count],
    ["Signals", dashboard.signal_count],
    ["Companies", dashboard.company_count],
    ["Nodes", dashboard.node_count],
    ["Theses", dashboard.thesis_count],
    ["Evidence gaps", dashboard.missing_assumption_count],
  ];

  return (
    <div className="mx-auto w-full max-w-[1500px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <section className="radar-grid relative overflow-hidden rounded-[28px] border border-line bg-ink px-6 py-9 text-canvas shadow-[0_24px_80px_rgba(30,43,36,0.16)] sm:px-9 lg:px-12 lg:py-12">
        <div className="absolute -right-20 -top-32 size-[420px] rounded-full border border-white/10" />
        <div className="relative max-w-3xl">
          <span className="rounded-full border border-accent/40 bg-accent/10 px-3 py-1 font-mono text-[11px] font-semibold uppercase tracking-[0.18em] text-accent">
            Week 08 · Connected
          </span>
          <h1 className="mt-7 text-4xl font-semibold leading-[1.04] tracking-[-0.045em] sm:text-5xl lg:text-6xl">
            Evidence, connected end to end.
          </h1>
          <p className="mt-6 max-w-2xl text-base leading-7 text-white/68">
            Real sources, structured signals, SQL graph context, cited answers,
            stored evaluation, and per-assumption evidence—without an investment
            verdict.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              href="/sources"
              className="rounded-full bg-accent px-5 py-3 text-sm font-semibold text-ink"
            >
              Enter source workspace →
            </Link>
            <Link
              href="/ask"
              className="rounded-full border border-white/20 px-5 py-3 text-sm font-semibold text-white"
            >
              Ask with evidence
            </Link>
          </div>
        </div>
      </section>

      <section className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        {stats.map(([label, value]) => (
          <article key={label} className="rounded-2xl border border-line bg-panel p-5">
            <p className="eyebrow">{label}</p>
            <p className="mt-3 text-3xl font-semibold">{value}</p>
          </article>
        ))}
      </section>

      <section className="mt-8 grid gap-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(340px,0.65fr)]">
        <div className="space-y-6">
          <div className="rounded-3xl border border-line bg-panel p-6">
            <div className="flex items-end justify-between gap-4 border-b border-line pb-5">
              <div>
                <p className="eyebrow">Latest corpus</p>
                <h2 className="mt-2 text-2xl font-semibold">Source documents</h2>
              </div>
              <Link href="/sources" className="text-xs font-semibold text-source">
                View all →
              </Link>
            </div>
            <div className="mt-3 divide-y divide-line">
              {dashboard.latest_sources.map((source) => (
                <Link
                  key={source.id}
                  href={`/sources/${source.id}`}
                  className="flex items-center justify-between gap-4 py-4"
                >
                  <div>
                    <p className="font-semibold">{source.title}</p>
                    <p className="mt-1 text-xs text-muted">
                      {source.signal_count} signals ·{" "}
                      {source.extraction_run_count} runs
                    </p>
                  </div>
                  <span className="text-muted">→</span>
                </Link>
              ))}
            </div>
          </div>

          <div>
            <p className="eyebrow">Monitored signal type</p>
            <h2 className="mt-2 text-2xl font-semibold">
              Capacity constraints
            </h2>
            <div className="mt-5 grid gap-4">
              {dashboard.capacity_constraint_signals.length ? (
                dashboard.capacity_constraint_signals.map((signal) => (
                  <TraceableSignalCard key={signal.id} signal={signal} />
                ))
              ) : (
                <div className="rounded-2xl border border-dashed border-line p-6 text-sm text-muted">
                  No persisted capacity-constraint signals.
                </div>
              )}
            </div>
          </div>
        </div>

        <aside className="space-y-5">
          <div className="rounded-3xl border border-line bg-panel p-6">
            <p className="eyebrow">Workspace map</p>
            <div className="mt-4 space-y-2">
              {workspaces.map(([href, code, label]) => (
                <Link
                  key={href}
                  href={href}
                  className="flex items-center justify-between rounded-xl border border-line bg-canvas/55 px-4 py-3 text-sm font-semibold transition hover:bg-white"
                >
                  <span>
                    <span className="mr-3 font-mono text-[9px] text-muted">
                      {code}
                    </span>
                    {label}
                  </span>
                  <span>→</span>
                </Link>
              ))}
            </div>
          </div>

          <div className="rounded-3xl border border-line bg-[#e8eee7] p-6">
            <p className="eyebrow">Latest evaluation</p>
            {dashboard.latest_evaluation_run ? (
              <>
                <h2 className="mt-3 font-semibold">
                  Run #{dashboard.latest_evaluation_run.id}
                </h2>
                <p className="mt-2 text-sm text-muted">
                  {dashboard.latest_evaluation_run.passed_cases} passed ·{" "}
                  {dashboard.latest_evaluation_run.partial_cases} partial ·{" "}
                  {dashboard.latest_evaluation_run.failed_cases} failed
                </p>
                <Link
                  href={`/evaluation/${dashboard.latest_evaluation_run.id}`}
                  className="mt-4 inline-block text-xs font-semibold text-source"
                >
                  Inspect expected vs actual →
                </Link>
              </>
            ) : (
              <p className="mt-3 text-sm text-muted">No stored run.</p>
            )}
          </div>

          <div className="rounded-3xl border border-missing/20 bg-missing/7 p-6">
            <p className="eyebrow">Product boundary</p>
            <h2 className="mt-3 font-semibold">
              {dashboard.missing_assumption_count} assumptions need evidence
            </h2>
            <p className="mt-2 text-xs leading-5 text-muted">
              Missing evidence is not a weaken signal. The system does not
              calculate an overall thesis score.
            </p>
          </div>
        </aside>
      </section>
    </div>
  );
}
