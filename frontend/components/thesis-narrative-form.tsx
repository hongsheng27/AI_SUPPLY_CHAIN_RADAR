"use client";

import Link from "next/link";
import { useActionState, useState } from "react";

import { createAndDecomposeThesisAction } from "@/app/theses/new/actions";
import { providerName } from "@/components/workspace-ui";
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
    <form action={formAction} className="flex flex-col gap-4">
      <div>
        <label htmlFor="raw_narrative" className="heading block">
          Your thesis, in your own words
        </label>
        <p className="mt-1 text-muted">
          What you expect to happen in the supply chain, and why.
        </p>
      </div>
      <textarea
        id="raw_narrative"
        name="raw_narrative"
        required
        rows={10}
        value={narrative}
        onChange={(event) => setNarrative(event.target.value)}
        readOnly={draftSaved}
        aria-describedby="narrative-length"
        className="field resize-y text-lg"
        placeholder="AI spending keeps advanced packaging tight through 2027, so substrate and memory suppliers stay sold out…"
      />
      <p
        id="narrative-length"
        className={`text-sm ${
          withinBounds || length === 0 ? "text-muted" : "text-against"
        }`}
      >
        {length.toLocaleString("en-US")} of{" "}
        {THESIS_NARRATIVE_MAX_LENGTH.toLocaleString("en-US")} characters, at
        least {THESIS_NARRATIVE_MIN_LENGTH}
      </p>

      {state.status === "error" ? (
        <p role="alert" className="notice notice-against">
          {state.message}
        </p>
      ) : null}

      {draftSaved ? (
        <div role="alert" className="notice notice-against">
          <p>
            Your text was saved as a draft, but the model did not split it:{" "}
            {state.message}
          </p>
          <Link
            href={`/theses/${state.thesisId}`}
            className="link mt-2 inline-block font-semibold"
          >
            Open the draft
          </Link>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <button
            type="submit"
            disabled={pending || !withinBounds}
            className="btn btn-ink"
          >
            {pending ? "Splitting…" : "Split into assumptions"}
          </button>
          <p className="text-[0.9375rem] text-muted">
            Calls {providerName(capabilities.llm_provider)} once. You check the result before
            anything is judged.
          </p>
        </div>
      )}
    </form>
  );
}
