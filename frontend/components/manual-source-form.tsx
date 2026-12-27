"use client";

import { useActionState } from "react";

import { createManualSourceAction } from "@/app/sources/new/actions";
import { sentenceCase } from "@/components/workspace-ui";
import {
  sourceTypes,
  type ManualSourceActionState,
  type ManualSourceField,
} from "@/lib/api/source-contract";

const initialState: ManualSourceActionState = {
  status: "idle",
  message: "",
};

export function ManualSourceForm() {
  const [state, formAction, pending] = useActionState(
    createManualSourceAction,
    initialState,
  );
  // What ties an input to the message about it.
  const describe = (name: ManualSourceField) => ({
    id: name,
    name,
    "aria-invalid": Boolean(state.fieldErrors?.[name]),
    "aria-describedby": state.fieldErrors?.[name] ? `${name}-error` : undefined,
  });
  const problem = (name: ManualSourceField) =>
    state.fieldErrors?.[name] ? (
      <p
        id={`${name}-error`}
        className="mt-1.5 text-[0.9375rem] font-semibold text-against"
      >
        {state.fieldErrors[name]}
      </p>
    ) : null;

  return (
    <form action={formAction} className="mt-4 max-w-4xl space-y-5">
      <div className="grid gap-5 md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div>
          <label htmlFor="title" className="font-semibold">
            Title
          </label>
          <input
            {...describe("title")}
            type="text"
            required
            placeholder="TSMC 2025 Annual Report"
            className="field mt-1.5"
          />
          {problem("title")}
        </div>
        <div>
          <label htmlFor="source_type" className="font-semibold">
            Type
          </label>
          <select
            {...describe("source_type")}
            defaultValue=""
            required
            className="field mt-1.5"
          >
            <option value="" disabled>
              Choose one
            </option>
            {sourceTypes.map((sourceType) => (
              <option key={sourceType} value={sourceType}>
                {sentenceCase(sourceType)}
              </option>
            ))}
          </select>
          {problem("source_type")}
        </div>
      </div>

      <div>
        <label htmlFor="url" className="font-semibold">
          Address of the original{" "}
          <span className="font-normal text-muted">(optional)</span>
        </label>
        <input
          {...describe("url")}
          type="url"
          inputMode="url"
          placeholder="https://example.com/report"
          className="field mt-1.5"
        />
        {problem("url")}
        <p className="mt-1.5 text-[0.9375rem] text-muted">
          An address that is already stored opens that document instead of
          saving a second copy.
        </p>
      </div>

      <div>
        <label htmlFor="raw_text" className="font-semibold">
          Text
        </label>
        <textarea
          {...describe("raw_text")}
          required
          maxLength={200_000}
          rows={12}
          placeholder="Paste the document's text here"
          className="field mt-1.5 resize-y font-serif text-[1.0625rem] leading-relaxed"
        />
        {problem("raw_text")}
        <p className="mt-1.5 text-[0.9375rem] text-muted">
          Up to 200,000 characters. Paste only text you are allowed to store.
        </p>
      </div>

      {state.status === "error" ? (
        <p role="alert" className="notice notice-against">
          {state.message}
        </p>
      ) : null}

      <button type="submit" disabled={pending} className="btn btn-ink">
        {pending ? "Saving…" : "Save the document"}
      </button>
    </form>
  );
}
