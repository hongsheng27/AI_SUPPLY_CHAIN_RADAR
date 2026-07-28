"use client";

import { useActionState } from "react";

import { extractSourceAction } from "@/app/sources/[sourceId]/actions";
import type {
  ExtractionFormState,
  ProviderCapabilities,
} from "@/lib/api/workspace-contract";

const initialState: ExtractionFormState = {
  status: "idle",
  message: "",
};

export function ExtractionButton({
  sourceId,
  capabilities,
}: {
  sourceId: number;
  capabilities: ProviderCapabilities;
}) {
  const action = extractSourceAction.bind(null, sourceId);
  const [state, formAction, pending] = useActionState(
    action,
    initialState,
  );

  return (
    <form action={formAction}>
      <button
        type="submit"
        disabled={pending}
        className="rounded-xl bg-ink px-5 py-3 text-sm font-semibold text-panel disabled:cursor-wait disabled:opacity-60"
      >
        {pending
          ? "Running extraction…"
          : `Run extraction · ${capabilities.llm_provider}`}
      </button>
      <p className="mt-2 max-w-xs text-xs leading-5 text-muted">
        Explicit action using configured LLM provider{" "}
        <strong>{capabilities.llm_provider}</strong>. Persists an
        ExtractionRun.
      </p>
      {state.status === "error" ? (
        <p role="alert" className="mt-2 text-xs text-weaken">
          {state.message}
        </p>
      ) : null}
    </form>
  );
}
