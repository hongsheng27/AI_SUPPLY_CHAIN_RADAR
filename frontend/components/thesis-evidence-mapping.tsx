"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useRef, useState } from "react";

import { mapEvidenceStepAction } from "@/app/theses/[thesisId]/actions";
import { formatEnum, plural } from "@/components/workspace-ui";
import type {
  AgentProgress,
  ChangedAssumption,
  MapEvidencePhase,
  MapEvidenceStepResult,
  ProviderCapabilities,
} from "@/lib/api/workspace-contract";

type Progress = { runId: number; done: number; total: number; failed: number };

type MappingPhase = "idle" | "running" | "done" | "stopped";

// What the last answer said comes next, and where round two stands.
type Round = { phase: MapEvidencePhase; agent: AgentProgress | null };

function formatElapsedTime(totalSeconds: number) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

// Done counts failed pairs too: a pair is done once the run has tried it.
function pairsLine({ done, total, failed }: Progress) {
  return `${done} of ${total} pairs done, ${failed} failed`;
}

// The round the step in flight works on (week-10.md §2.6 階段三). Round one
// judges the planned candidates. Round two runs one queued agent per step,
// then judges what that agent nominated before the next one runs. A run
// without the agent phase has one round, so there is nothing to tell apart.
function stageLine({ phase, agent }: Round) {
  if (agent === null || phase === "done") {
    return null;
  }
  if (!agent.planned) {
    return "Round one · judging the planned candidates";
  }

  const agents = agent.ran + agent.queued;
  return phase === "agent"
    ? `Round two · agent ${agent.ran + 1} of ${agents} is searching`
    : `Round two · judging what agent ${agent.ran} of ${agents} nominated`;
}

// Batch evidence mapping (week-10.md §2.5): the page drives a run one step per
// request, as the batch source operations do, until the API says it is done.
// The run lives on the server, so leaving or reloading the page loses nothing:
// the page reads the open run back and continues it from where it stopped.
export function ThesisEvidenceMapping({
  thesisId,
  capabilities,
  openRun,
}: {
  thesisId: number;
  capabilities: ProviderCapabilities;
  // The thesis's open run as the server read it, if there is one.
  openRun: Progress | null;
}) {
  const router = useRouter();
  const [phase, setPhase] = useState<MappingPhase>("idle");
  const [confirmed, setConfirmed] = useState(false);
  const [progress, setProgress] = useState<Progress | null>(null);
  const [round, setRound] = useState<Round | null>(null);
  const [changed, setChanged] = useState<ChangedAssumption[] | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [stopping, setStopping] = useState(false);
  const inFlight = useRef(false);
  const stopRequested = useRef(false);
  const startedAt = useRef<number | null>(null);
  // False once the page is left, so the loop stops asking for more steps.
  const mounted = useRef(true);
  const running = phase === "running";

  useEffect(() => {
    mounted.current = true;

    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    if (!running || startedAt.current === null) {
      return;
    }

    const updateElapsedTime = () => {
      if (startedAt.current !== null) {
        setElapsedSeconds(
          Math.floor((Date.now() - startedAt.current) / 1000),
        );
      }
    };
    const intervalId = window.setInterval(updateElapsedTime, 1000);
    updateElapsedTime();

    return () => window.clearInterval(intervalId);
  }, [running]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!confirmed || inFlight.current) {
      return;
    }

    // The server's word on which run is open, read when the page rendered.
    let runId = openRun?.runId ?? null;
    // The progress before each step, to tell what the step did.
    let previous: Progress | null = openRun;

    inFlight.current = true;
    stopRequested.current = false;
    startedAt.current = Date.now();
    setPhase("running");
    setStopping(false);
    setProgress(openRun);
    setRound(null);
    setChanged(null);
    setMessage(null);
    setElapsedSeconds(0);

    let finalPhase: MappingPhase = "stopped";

    try {
      for (;;) {
        let result: MapEvidenceStepResult;

        try {
          result = await mapEvidenceStepAction(thesisId, runId);
        } catch (error) {
          result = {
            response: null,
            error_message:
              error instanceof Error
                ? error.message
                : "The step failed before the API answered.",
          };
        }

        // The page was left: the step that just ended is saved on the server,
        // and the run stays open for this button to continue another time.
        if (!mounted.current) {
          break;
        }

        const response = result.response;

        if (response === null) {
          setMessage(
            `The run stopped: ${result.error_message ?? "no answer came back."}`,
          );
          break;
        }

        runId = response.run_id;
        const current: Progress = {
          runId: response.run_id,
          done: response.done,
          total: response.total,
          failed: response.failed,
        };
        setProgress(current);
        setRound({ phase: response.phase, agent: response.agent });

        if (response.phase === "done") {
          setChanged(response.changed_assumptions ?? []);
          finalPhase = "done";
          break;
        }

        if (previous !== null) {
          const doneInStep = current.done - previous.done;
          // An agent step judges no pair, but it runs one queued agent and
          // each agent runs once: after it, another agent is next or the
          // agent's nominations have added pairs. Planning the agents once
          // round one is judged also ends with an agent next.
          const movedOn =
            doneInStep > 0 ||
            response.phase === "agent" ||
            current.total > previous.total;

          // Every other step judges at least one pair or closes the run, so a
          // step that did none of these would make this loop ask forever.
          if (!movedOn) {
            setMessage(
              "The run reported no progress, so the page stopped asking. It stays open; continue it to try again.",
            );
            break;
          }

          // Every pair failing points at the judge or its prompt rather than
          // at one bad pair, and a failed answer may still have been paid for.
          if (
            doneInStep > 0 &&
            current.failed - previous.failed === doneInStep
          ) {
            setMessage(
              "Every pair in the last step failed, so the page stopped asking. The run stays open; check its trace for the errors before continuing.",
            );
            break;
          }
        }
        previous = current;

        if (stopRequested.current) {
          setMessage(
            "Stopped after this step. The run stays open; continue it any time.",
          );
          break;
        }
      }
    } finally {
      startedAt.current = null;
      inFlight.current = false;

      if (mounted.current) {
        setPhase(finalPhase);
        setConfirmed(false);
        setStopping(false);
        // The judgments and the run changed on the server: read them again.
        router.refresh();
      }
    }
  }

  const shown = running ? progress : (progress ?? openRun);
  const stage = round ? stageLine(round) : null;
  // Round two's result, once the run is done: only a run with the agent phase
  // has one.
  const roundTwo = round?.agent?.planned ? round.agent : null;
  const buttonLabel = running
    ? progress
      ? round?.phase === "agent"
        ? `Agent searching · ${pairsLine(progress)}…`
        : `Judging · ${pairsLine(progress)}…`
      : "Opening a run…"
    : openRun
      ? `Continue run #${openRun.runId} · ${openRun.done} of ${openRun.total} done`
      : `Map evidence · ${capabilities.llm_provider}`;

  return (
    <section className="mt-8 rounded-3xl border border-line bg-panel p-6 sm:p-7">
      <div className="flex flex-col gap-3 border-b border-line pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Explicit provider action</p>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.03em]">
            Map evidence to these assumptions
          </h2>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">
            Opening a run plans candidate signals for each assumption, which
            embeds signal summaries. Each step then asks the judge about up to
            ten candidate pairs. A pair judged before is never judged again.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <span className="rounded-full border border-line bg-canvas px-2.5 py-1 font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
            LLM · {capabilities.llm_provider} ·{" "}
            {capabilities.real_llm_enabled ? "real" : "mock"}
          </span>
          <span className="rounded-full border border-line bg-canvas px-2.5 py-1 font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
            Embeddings · {capabilities.embedding_provider} ·{" "}
            {capabilities.real_embedding_enabled ? "real" : "mock"}
          </span>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="mt-6 max-w-2xl">
        <label className="flex items-start gap-3 text-xs leading-5 text-muted">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(event) => setConfirmed(event.target.checked)}
            required
            disabled={running}
            className="mt-0.5 size-4 accent-ink"
          />
          <span>
            I confirm this run may call the configured LLM once for each
            candidate pair, and the embedding provider while it plans, and
            persist the judgments.
          </span>
        </label>

        <button
          type="submit"
          disabled={running}
          className="mt-5 inline-flex min-h-11 w-full items-center justify-center rounded-xl bg-ink px-5 text-sm font-semibold text-panel transition hover:bg-support disabled:cursor-wait disabled:opacity-60"
        >
          {buttonLabel}
        </button>
      </form>

      {running ? (
        <div
          role="status"
          className="mt-4 max-w-2xl rounded-xl border border-source/25 bg-source/8 px-4 py-3"
        >
          <div className="flex items-center justify-between gap-3 text-xs font-semibold text-ink">
            <span>
              {shown
                ? `Run #${shown.runId} · ${pairsLine(shown)}`
                : "Planning candidates…"}
            </span>
            <span className="font-mono text-[10px] text-muted">
              {formatElapsedTime(elapsedSeconds)} elapsed
            </span>
          </div>
          {stage ? (
            <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.08em] text-source">
              {stage}
            </p>
          ) : null}
          <p className="mt-2 text-[11px] leading-4 text-muted">
            Keep this page open while it runs. If you leave or reload it, the
            page stops asking after the step in progress, which still finishes
            on the server; the run stays open and this button continues it.
          </p>
          <button
            type="button"
            onClick={() => {
              stopRequested.current = true;
              setStopping(true);
            }}
            disabled={stopping}
            className="mt-3 rounded-lg border border-line px-3 py-1.5 text-xs font-semibold text-ink hover:bg-canvas disabled:cursor-wait disabled:opacity-60"
          >
            {stopping ? "Stopping after this step…" : "Stop after this step"}
          </button>
        </div>
      ) : null}

      {!running && openRun && phase === "idle" ? (
        <p
          role="status"
          className="mt-4 max-w-2xl rounded-xl border border-source/25 bg-source/8 px-4 py-3 text-xs leading-5 text-ink"
        >
          Run #{openRun.runId} is open: {pairsLine(openRun)}. Continue it to
          judge the rest.
        </p>
      ) : null}

      {phase === "stopped" && message ? (
        <p
          role="alert"
          className="mt-4 max-w-2xl rounded-xl border border-weaken/25 bg-weaken/8 px-4 py-3 text-xs leading-5 text-weaken"
        >
          {message}
          {shown ? ` So far: ${pairsLine(shown)}.` : null}
        </p>
      ) : null}

      {phase === "done" && progress ? (
        <div
          role="status"
          className="mt-4 max-w-3xl rounded-xl border border-support/25 bg-support/8 px-4 py-3 text-xs leading-5 text-ink"
        >
          <p className="font-semibold">
            Run #{progress.runId} finished: {pairsLine(progress)}.
          </p>
          {changed && changed.length ? (
            <>
              <p className="mt-2">
                This run changed the evidence state of {changed.length}{" "}
                {changed.length === 1 ? "assumption" : "assumptions"}:
              </p>
              <ul className="mt-2 space-y-1.5">
                {changed.map((change) => (
                  <li key={change.assumption_id}>
                    <span className="font-semibold">{change.description}</span>{" "}
                    <span className="text-muted">
                      {formatEnum(change.before)} → {formatEnum(change.after)}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p className="mt-2">
              No assumption changed its evidence state in this run.
            </p>
          )}
          {roundTwo ? (
            <p className="mt-2">
              {roundTwo.ran
                ? `Round two: ${plural(roundTwo.ran, "agent")} looked for what round one missed. Any judgment an agent brought in is marked “found by agent”.`
                : "Round two: no assumption called for an agent."}
            </p>
          ) : null}
          {progress.failed > 0 ? (
            <p className="mt-2 text-muted">
              Failed pairs are not tried again in this run; the next run plans
              them afresh.
            </p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
