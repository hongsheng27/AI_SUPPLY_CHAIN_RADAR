"use client";

import { useActionState } from "react";

import { extractSourceAction } from "@/app/sources/[sourceId]/actions";
import { providerName } from "@/components/workspace-ui";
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
  again,
}: {
  sourceId: number;
  capabilities: ProviderCapabilities;
  // Whether the document has been read before.
  again: boolean;
}) {
  const action = extractSourceAction.bind(null, sourceId);
  const [state, formAction, pending] = useActionState(action, initialState);

  return (
    <form action={formAction} className="max-w-md">
      <button
        type="submit"
        disabled={pending}
        className={`btn ${again ? "" : "btn-ink"}`}
      >
        {pending ? "Reading…" : again ? "Find the signals again" : "Find signals"}
      </button>
      <p className="mt-2 text-sm text-muted">
        {again
          ? `Calls ${providerName(capabilities.llm_provider)} and replaces the signals below. A thesis then has to judge the new ones.`
          : `Calls ${providerName(capabilities.llm_provider)} to read the document.`}
      </p>
      {state.status === "error" ? (
        <p role="alert" className="notice notice-against mt-3">
          {state.message}
        </p>
      ) : null}
    </form>
  );
}
