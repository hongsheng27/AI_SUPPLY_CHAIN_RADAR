"use client";

import { useActionState, useState } from "react";

import {
  confirmThesisAction,
  redecomposeThesisAction,
  type ThesisDraftActionState,
} from "@/app/theses/[thesisId]/actions";

// The API's limit: TITLE_MAX_LENGTH in backend/app/schemas/thesis_write.py.
const TITLE_MAX_LENGTH = 200;

const initialState: ThesisDraftActionState = { status: "idle", message: "" };

export function ThesisConfirmPanel({
  thesisId,
  title,
  provider,
  hasAssumptions,
}: {
  thesisId: number;
  title: string;
  provider: string;
  hasAssumptions: boolean;
}) {
  const [decomposeState, decomposeAction, decomposing] = useActionState(
    redecomposeThesisAction.bind(null, thesisId),
    initialState,
  );
  const [confirmState, confirmAction, confirming] = useActionState(
    confirmThesisAction.bind(null, thesisId, title),
    initialState,
  );
  // Controlled, so an edited title survives the form reset after a failed
  // action.
  const [draftTitle, setDraftTitle] = useState(title);
  const length = draftTitle.trim().length;
  const busy = decomposing || confirming;
  const decomposeLabel = hasAssumptions ? "Re-decompose" : "Decompose";

  return (
    <form
      action={confirmAction}
      className="rounded-3xl border border-line bg-panel p-5 sm:p-7 lg:p-9"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <label
          htmlFor="thesis-title"
          className="block text-sm font-semibold text-ink"
        >
          Title
        </label>
        <span
          className={`font-mono text-[10px] uppercase tracking-[0.1em] ${
            length === 0 ? "text-weaken" : "text-muted"
          }`}
        >
          {length} / {TITLE_MAX_LENGTH} characters
        </span>
      </div>
      <p className="mt-1 text-xs leading-5 text-muted">
        Drafted by the model from your narrative. Change it here before you
        confirm.
      </p>
      <input
        id="thesis-title"
        name="title"
        type="text"
        required
        maxLength={TITLE_MAX_LENGTH}
        value={draftTitle}
        onChange={(event) => setDraftTitle(event.target.value)}
        // Enter would submit the form, and both buttons are deliberate steps:
        // one calls the model, the other cannot be undone.
        onKeyDown={(event) => {
          if (event.key === "Enter") event.preventDefault();
        }}
        readOnly={busy}
        className="mt-3 w-full rounded-xl border border-line bg-panel px-4 py-3 text-sm leading-6 outline-none transition focus:border-source focus:ring-3 focus:ring-source/10 read-only:opacity-70"
      />

      {decomposeState.status === "error" ? (
        <div
          role="alert"
          className="mt-4 rounded-xl border border-weaken/25 bg-weaken/8 px-4 py-3 text-sm leading-6 text-weaken"
        >
          {decomposeState.message}
        </div>
      ) : null}
      {confirmState.status === "error" ? (
        <div
          role="alert"
          className="mt-4 rounded-xl border border-weaken/25 bg-weaken/8 px-4 py-3 text-sm leading-6 text-weaken"
        >
          {confirmState.message}
        </div>
      ) : null}

      <div className="mt-6 flex flex-col gap-4 border-t border-line pt-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="max-w-xl space-y-2 text-xs leading-5 text-muted">
          <p>
            ⚠ {decomposeLabel} calls the configured LLM provider{" "}
            <strong>{provider}</strong> once and replaces the title and every
            assumption.
          </p>
          <p>
            Confirm calls no model. A confirmed thesis can no longer be
            decomposed; to change it, archive it and start a new one.
          </p>
          {hasAssumptions ? null : (
            <p>Confirm needs at least one assumption: decompose first.</p>
          )}
        </div>
        <div className="flex flex-col gap-3 sm:flex-row">
          {/* formNoValidate: re-decomposing does not use the title, so a blank
              one must not block it. */}
          <button
            type="submit"
            formAction={decomposeAction}
            formNoValidate
            disabled={busy}
            className="inline-flex min-h-11 items-center justify-center rounded-xl border border-line bg-panel px-5 text-sm font-semibold text-ink transition hover:border-source hover:text-source focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink disabled:cursor-not-allowed disabled:opacity-60"
          >
            {decomposing ? "Decomposing…" : `${decomposeLabel} · ${provider}`}
          </button>
          <button
            type="submit"
            disabled={busy || !hasAssumptions || length === 0}
            className="inline-flex min-h-11 items-center justify-center rounded-xl bg-ink px-5 text-sm font-semibold text-panel transition hover:bg-support focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink disabled:cursor-not-allowed disabled:opacity-60"
          >
            {confirming ? "Confirming…" : "Confirm and start tracking"}
          </button>
        </div>
      </div>
    </form>
  );
}
