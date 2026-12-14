"use client";

import Link from "next/link";
import { useActionState, useState } from "react";

import { createAndDecomposeThesisAction } from "@/app/theses/new/actions";
import {
  THESIS_NARRATIVE_MAX_LENGTH,
  THESIS_NARRATIVE_MIN_LENGTH,
  type ProviderCapabilities,
  type ThesisNarrativeFormState,
} from "@/lib/api/workspace-contract";

const initialState: ThesisNarrativeFormState = {
  status: "idle",
  message: "",
};

export function ThesisNarrativeForm({
  capabilities,
}: {
  capabilities: ProviderCapabilities;
}) {
  const [state, formAction, pending] = useActionState(
    createAndDecomposeThesisAction,
    initialState,
  );
  // Controlled, so the text survives the form reset React does after an action
  // and the user never has to paste it again after an error.
  const [narrative, setNarrative] = useState("");
  const length = narrative.trim().length;
  const withinBounds =
    length >= THESIS_NARRATIVE_MIN_LENGTH &&
    length <= THESIS_NARRATIVE_MAX_LENGTH;
  // The draft exists once decomposition has failed; submitting again would
  // create a second one.
  const draftSaved = state.status === "decompose_failed";

  return (
    <form action={formAction} className="space-y-6">
      <div>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <label
            htmlFor="raw_narrative"
            className="block text-sm font-semibold text-ink"
          >
            Your narrative
          </label>
          <span
            className={`font-mono text-[10px] uppercase tracking-[0.1em] ${
              withinBounds || length === 0 ? "text-muted" : "text-weaken"
            }`}
          >
            {length.toLocaleString()} /{" "}
            {THESIS_NARRATIVE_MAX_LENGTH.toLocaleString()} characters · at
            least {THESIS_NARRATIVE_MIN_LENGTH}
          </span>
        </div>
        <p className="mt-1 text-xs leading-5 text-muted">
          In your own words: what you expect to happen in the supply chain, and
          why. The decomposition uses only what you write here.
        </p>
        <textarea
          id="raw_narrative"
          name="raw_narrative"
          required
          rows={10}
          value={narrative}
          onChange={(event) => setNarrative(event.target.value)}
          readOnly={draftSaved}
          className="mt-3 w-full resize-y rounded-xl border border-line bg-panel px-4 py-3 text-sm leading-6 outline-none transition placeholder:text-muted/65 focus:border-source focus:ring-3 focus:ring-source/10 read-only:opacity-70"
          placeholder="e.g. AI capex keeps CoWoS capacity tight through 2026, so substrate and HBM suppliers stay sold out…"
        />
      </div>

      {state.status === "error" ? (
        <div
          role="alert"
          className="rounded-xl border border-weaken/25 bg-weaken/8 px-4 py-3 text-sm text-weaken"
        >
          {state.message}
        </div>
      ) : null}

      {draftSaved ? (
        <div
          role="alert"
          className="rounded-xl border border-weaken/25 bg-weaken/8 px-4 py-3 text-sm leading-6 text-weaken"
        >
          <p>
            The draft was saved with your narrative, but the decomposition
            failed: {state.message}
          </p>
          <Link
            href={`/theses/${state.thesisId}`}
            className="mt-2 inline-block font-semibold underline underline-offset-4"
          >
            Open draft #{state.thesisId} →
          </Link>
        </div>
      ) : (
        <div className="flex flex-col-reverse gap-3 border-t border-line pt-6 sm:flex-row sm:items-center sm:justify-between">
          <p className="max-w-xl text-xs leading-5 text-muted">
            ⚠ Calls the configured LLM provider{" "}
            <strong>{capabilities.llm_provider}</strong> once, to split the
            narrative into draft assumptions. Nothing is tracked until you
            review and confirm them.
          </p>
          <button
            type="submit"
            disabled={pending || !withinBounds}
            className="inline-flex min-h-11 items-center justify-center rounded-xl bg-ink px-5 text-sm font-semibold text-panel transition hover:bg-support focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink disabled:cursor-not-allowed disabled:opacity-60"
          >
            {pending
              ? "Creating and decomposing…"
              : `Create and decompose · ${capabilities.llm_provider}`}
          </button>
        </div>
      )}
    </form>
  );
}
