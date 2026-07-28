"use client";

import { useActionState } from "react";

import { indexSourceAction } from "@/app/sources/[sourceId]/actions";
import type {
  IndexingFormState,
  SourceSearchIndexRead,
} from "@/lib/api/source-contract";
import type { ProviderCapabilities } from "@/lib/api/workspace-contract";

const initialState: IndexingFormState = {
  status: "idle",
  message: "",
};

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
  const [state, formAction, pending] = useActionState(
    action,
    initialState,
  );
  const indexed = searchIndex.status === "indexed";

  const label = pending
    ? "Indexing for search…"
    : indexed
      ? "Indexed for search"
      : searchIndex.status === "partial"
        ? `Resume indexing · ${capabilities.embedding_provider}`
        : `Index for search · ${capabilities.embedding_provider}`;

  return (
    <form action={formAction}>
      <div className="flex items-center justify-between gap-3">
        <p className="font-mono text-[9px] font-semibold uppercase tracking-[0.12em] text-muted">
          Search index
        </p>
        <span
          className={`rounded-full border px-2.5 py-1 font-mono text-[9px] font-semibold uppercase tracking-[0.08em] ${
            indexed
              ? "border-support/25 bg-support/8 text-support"
              : "border-line bg-canvas text-muted"
          }`}
        >
          {searchIndex.status.replaceAll("_", " ")}
        </span>
      </div>

      <button
        type="submit"
        disabled={pending || indexed}
        className={`mt-3 w-full rounded-xl px-5 py-3 text-sm font-semibold disabled:cursor-default ${
          indexed
            ? "border border-support/25 bg-support/8 text-support"
            : "bg-ink text-panel disabled:cursor-wait disabled:opacity-60"
        }`}
      >
        {label}
      </button>

      <p className="mt-2 text-xs leading-5 text-muted">
        {searchIndex.embedded_chunk_count} /{" "}
        {searchIndex.chunk_count || "—"} chunks embedded. Explicit
        action uses <strong>{capabilities.embedding_provider}</strong>.
      </p>

      {state.status === "error" ? (
        <p role="alert" className="mt-2 text-xs text-weaken">
          {state.message}
        </p>
      ) : null}
    </form>
  );
}
