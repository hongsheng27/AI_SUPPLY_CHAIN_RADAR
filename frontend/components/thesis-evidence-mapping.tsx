"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useRef, useState } from "react";

import { mapEvidenceStepAction } from "@/app/theses/[thesisId]/actions";
import { PageHead, plural, providerName } from "@/components/workspace-ui";
import type {
  AgentProgress,
  ChangedAssumption,
  MapEvidencePhase,
  MapEvidenceStepResult,
  ProviderCapabilities,
} from "@/lib/api/workspace-contract";
import { STATE_LABEL } from "@/lib/judgments";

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
  return `${done} of ${plural(total, "pair")} done${failed ? `, ${failed} failed` : ""}`;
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
    return "Judging the signals the search found";
  }

  const agents = agent.ran + agent.queued;
  return phase === "agent"
    ? `Agent ${agent.ran + 1} of ${agents} is looking for what the search missed`
    : `Judging what agent ${agent.ran} of ${agents} found`;
}

// Batch evidence mapping (week-10.md §2.5): the page drives a run one step per
// request, as the batch source operations do, until the API says it is done.
// The run lives on the server, so leaving or reloading the page loses nothing:
// the page reads the open run back and continues it from where it stopped.
//
// It is the top of the thesis page: the button beside the title opens the panel
// below it. An open run starts with the panel open.
export function ThesisEvidenceMapping({
  thesisId,
  title,
  above,
  capabilities,
  openRun,
  children,
}: {
  thesisId: number;
  title: string;
  above: React.ReactNode;
  capabilities: ProviderCapabilities;
  // The thesis's open run as the server read it, if there is one.
  openRun: Progress | null;
  // What stands under the title.
  children: React.ReactNode;
}) {
  const router = useRouter();
  const [expanded, setExpanded] = useState(openRun !== null);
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
    ? "Judging…"
    : openRun
      ? "Continue judging"
      : "Start judging";

  return (
    <>
      <PageHead
        above={above}
        title={title}
        action={
          <button
            type="button"
            className="btn btn-ink"
            aria-expanded={expanded}
            aria-controls="judge-signals"
            onClick={() => setExpanded(!expanded)}
          >
            Judge new signals
          </button>
        }
      >
        {children}
      </PageHead>

      <section
        id="judge-signals"
        hidden={!expanded}
        aria-label="Judge new signals"
        className="wrap mb-8 border-y border-ink bg-paper py-7"
      >
        <div className="max-w-2xl">
          <p>
            This looks for signals that fit each assumption, then asks{" "}
            {providerName(capabilities.llm_provider)} about each pair: for, against or
            neither. A pair that was judged before is not judged again.
          </p>

          <form onSubmit={handleSubmit} className="mt-4">
            <label className="flex items-start gap-3">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(event) => setConfirmed(event.target.checked)}
                required
                disabled={running}
                className="mt-1 size-4 shrink-0 accent-ink"
              />
              <span>
                Yes, call {providerName(capabilities.llm_provider)} once for each new pair and{" "}
                {providerName(capabilities.embedding_provider)} for the search, and keep the
                answers.
                {capabilities.real_llm_enabled ? " These calls cost money." : ""}
              </span>
            </label>
            <button
              type="submit"
              disabled={running}
              className="btn btn-ink mt-4"
            >
              {buttonLabel}
            </button>
          </form>

          {running ? (
            <div role="status" className="notice mt-5">
              <p className="font-semibold">
                {shown
                  ? `Run ${shown.runId}: ${pairsLine(shown)}`
                  : "Looking for signals…"}
                <span className="ml-3 font-normal text-muted">
                  {formatElapsedTime(elapsedSeconds)}
                </span>
              </p>
              {shown && shown.total ? (
                <progress
                  className="mt-2 block h-1.5 w-full accent-ink"
                  max={shown.total}
                  value={shown.done}
                  aria-label="Pairs done"
                />
              ) : null}
              {stage ? <p className="mt-1.5">{stage}.</p> : null}
              <p className="mt-1.5 text-muted">
                Keep this page open. If you leave, the step in progress still
                finishes, and you can continue the run later.
              </p>
              <button
                type="button"
                onClick={() => {
                  stopRequested.current = true;
                  setStopping(true);
                }}
                disabled={stopping}
                className="btn mt-3"
              >
                {stopping ? "Stopping after this step…" : "Stop after this step"}
              </button>
            </div>
          ) : null}

          {!running && openRun && phase === "idle" ? (
            <p role="status" className="notice mt-5">
              Run {openRun.runId} is not finished: {pairsLine(openRun)}.
              Continue it to judge the rest.
            </p>
          ) : null}

          {phase === "stopped" && message ? (
            <p role="alert" className="notice notice-against mt-5">
              {message}
              {shown ? ` So far: ${pairsLine(shown)}.` : null}
            </p>
          ) : null}

          {phase === "done" && progress ? (
            <div role="status" className="notice mt-5 space-y-2">
              <p className="font-semibold">
                Run {progress.runId} finished: {pairsLine(progress)}.
              </p>
              {changed && changed.length ? (
                <>
                  <p>{plural(changed.length, "assumption")} changed:</p>
                  <ul className="space-y-1.5">
                    {changed.map((change) => (
                      <li key={change.assumption_id}>
                        <b>{change.description}</b> From{" "}
                        {STATE_LABEL[change.before].toLowerCase()} to{" "}
                        {STATE_LABEL[change.after].toLowerCase()}.
                      </li>
                    ))}
                  </ul>
                </>
              ) : (
                <p>No assumption changed its state.</p>
              )}
              {roundTwo ? (
                <p>
                  {roundTwo.ran
                    ? `${plural(roundTwo.ran, "agent")} looked for what the search missed. Signals they brought in say “Found by the agent”.`
                    : "No assumption needed an agent to look further."}
                </p>
              ) : null}
              {progress.failed > 0 ? (
                <p>The next run tries the failed pairs again.</p>
              ) : null}
            </div>
          ) : null}
        </div>
      </section>
    </>
  );
}
