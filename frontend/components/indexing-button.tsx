"use client";

import { useActionState } from "react";

import { indexSourceAction } from "@/app/sources/[sourceId]/actions";
import { providerName } from "@/components/workspace-ui";
import type {
  IndexingFormState,
  SourceSearchIndexRead,
} from "@/lib/api/source-contract";
import type { ProviderCapabilities } from "@/lib/api/workspace-contract";

const initialState: IndexingFormState = {
  status: "idle",
  message: "",
};

// Shown until the whole document can be searched.
export function IndexingButton({
  sourceId,
  searchIndex,
  capabilities,
}: {
  sourceId: number;
  searchIndex: SourceSearchIndexRead;
  capabilities: ProviderCapabilities;
}) {
  const action = indexSourceAction.bind(null, sourceId);
  const [state, formAction, pending] = useActionState(action, initialState);
  if (searchIndex.status === "indexed") return null;

  return (
    <form action={formAction} className="max-w-md">
      <button type="submit" disabled={pending} className="btn">
        {pending ? "Preparing…" : "Make searchable for Ask"}
      </button>
      <p className="mt-2 text-sm text-muted">
        Calls {providerName(capabilities.embedding_provider)}.
        {searchIndex.status === "partial"
          ? ` ${searchIndex.embedded_chunk_count} of ${searchIndex.chunk_count} passages are ready.`
          : ""}
      </p>
      {state.status === "error" ? (
        <p role="alert" className="notice notice-against mt-3">
          {state.message}
        </p>
      ) : null}
    </form>
  );
}
