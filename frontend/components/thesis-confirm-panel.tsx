"use client";

import { useActionState, useState } from "react";

import {
  confirmThesisAction,
  redecomposeThesisAction,
  type ThesisDraftActionState,
} from "@/app/theses/[thesisId]/actions";
import { providerName } from "@/components/workspace-ui";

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
  const decomposeLabel = hasAssumptions ? "Split it again" : "Split the text";

  return (
    <form action={confirmAction} className="flex flex-col gap-4">
      <div>
        <label htmlFor="thesis-title" className="heading block">
          Title
        </label>
        <p className="mt-1 text-[0.9375rem] text-muted">
          The model wrote it from your text. Change it before you confirm.
        </p>
      </div>
      <textarea
        id="thesis-title"
        name="title"
        rows={3}
        required
        maxLength={TITLE_MAX_LENGTH}
        value={draftTitle}
        // A title is one line; the field is tall only to show all of it.
        onChange={(event) =>
          setDraftTitle(event.target.value.replace(/\s*\n\s*/g, " "))
        }
        readOnly={busy}
        className="field"
      />

      {decomposeState.status === "error" ? (
        <p role="alert" className="notice notice-against">
          {decomposeState.message}
        </p>
      ) : null}
      {confirmState.status === "error" ? (
        <p role="alert" className="notice notice-against">
          {confirmState.message}
        </p>
      ) : null}

      <div className="flex flex-wrap gap-2.5">
        <button
          type="submit"
          disabled={busy || !hasAssumptions || length === 0}
          className="btn btn-ink"
        >
          {confirming ? "Confirming…" : "Confirm this thesis"}
        </button>
        {/* formNoValidate: splitting again does not use the title, so a blank
            one must not block it. */}
        <button
          type="submit"
          formAction={decomposeAction}
          formNoValidate
          disabled={busy}
          className="btn"
        >
          {decomposing ? "Splitting…" : decomposeLabel}
        </button>
      </div>
      <p className="text-[0.9375rem] text-muted">
        {hasAssumptions
          ? "A confirmed thesis cannot be split again; to change it, start a new one. "
          : "Split the text first: a thesis needs at least one assumption. "}
        {decomposeLabel} calls {providerName(provider)} once and replaces the title and every
        assumption.
      </p>
    </form>
  );
}
