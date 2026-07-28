"use client";

import { useActionState } from "react";

import { createManualSourceAction } from "@/app/sources/new/actions";
import {
  sourceTypes,
  type ManualSourceActionState,
} from "@/lib/api/source-contract";

const initialState: ManualSourceActionState = {
  status: "idle",
  message: "",
};

function formatSourceType(value: string) {
  return value.replaceAll("_", " ");
}

type FieldErrorProps = {
  id: string;
  message?: string;
};

function FieldError({ id, message }: FieldErrorProps) {
  if (!message) {
    return null;
  }

  return (
    <p id={id} className="mt-2 text-xs font-medium text-weaken">
      {message}
    </p>
  );
}

export function ManualSourceForm() {
  const [state, formAction, pending] = useActionState(
    createManualSourceAction,
    initialState,
  );

  return (
    <form action={formAction} className="space-y-7">
      <div className="grid gap-6 lg:grid-cols-2">
        <div>
          <label
            htmlFor="title"
            className="block text-sm font-semibold text-ink"
          >
            Title
          </label>
          <p className="mt-1 text-xs leading-5 text-muted">
            Use the real document or article title.
          </p>
          <input
            id="title"
            name="title"
            type="text"
            required
            aria-invalid={Boolean(state.fieldErrors?.title)}
            aria-describedby={
              state.fieldErrors?.title ? "title-error" : undefined
            }
            className="mt-3 w-full rounded-xl border border-line bg-panel px-4 py-3 text-sm outline-none transition placeholder:text-muted/65 focus:border-source focus:ring-3 focus:ring-source/10"
            placeholder="TSMC 2025 Annual Report"
          />
          <FieldError
            id="title-error"
            message={state.fieldErrors?.title}
          />
        </div>

        <div>
          <label
            htmlFor="source_type"
            className="block text-sm font-semibold text-ink"
          >
            Source type
          </label>
          <p className="mt-1 text-xs leading-5 text-muted">
            This value is validated against the API enum.
          </p>
          <select
            id="source_type"
            name="source_type"
            defaultValue=""
            required
            aria-invalid={Boolean(state.fieldErrors?.source_type)}
            aria-describedby={
              state.fieldErrors?.source_type
                ? "source-type-error"
                : undefined
            }
            className="mt-3 w-full rounded-xl border border-line bg-panel px-4 py-3 text-sm outline-none transition focus:border-source focus:ring-3 focus:ring-source/10"
          >
            <option value="" disabled>
              Select a source type
            </option>
            {sourceTypes.map((sourceType) => (
              <option key={sourceType} value={sourceType}>
                {formatSourceType(sourceType)}
              </option>
            ))}
          </select>
          <FieldError
            id="source-type-error"
            message={state.fieldErrors?.source_type}
          />
        </div>
      </div>

      <div>
        <label
          htmlFor="url"
          className="block text-sm font-semibold text-ink"
        >
          Source URL <span className="font-normal text-muted">(optional)</span>
        </label>
        <p className="mt-1 text-xs leading-5 text-muted">
          A duplicate URL resolves to the existing SourceDocument instead of
          creating another copy.
        </p>
        <input
          id="url"
          name="url"
          type="url"
          inputMode="url"
          aria-invalid={Boolean(state.fieldErrors?.url)}
          aria-describedby={
            state.fieldErrors?.url ? "url-error" : undefined
          }
          className="mt-3 w-full rounded-xl border border-line bg-panel px-4 py-3 text-sm outline-none transition placeholder:text-muted/65 focus:border-source focus:ring-3 focus:ring-source/10"
          placeholder="https://example.com/report"
        />
        <FieldError id="url-error" message={state.fieldErrors?.url} />
      </div>

      <div>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <label
            htmlFor="raw_text"
            className="block text-sm font-semibold text-ink"
          >
            Source text
          </label>
          <span className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
            Max 200,000 characters
          </span>
        </div>
        <p className="mt-1 text-xs leading-5 text-muted">
          Paste only text you are permitted to store in this closed corpus.
        </p>
        <textarea
          id="raw_text"
          name="raw_text"
          required
          maxLength={200_000}
          rows={16}
          aria-invalid={Boolean(state.fieldErrors?.raw_text)}
          aria-describedby={
            state.fieldErrors?.raw_text ? "raw-text-error" : undefined
          }
          className="mt-3 w-full resize-y rounded-xl border border-line bg-panel px-4 py-3 font-mono text-xs leading-6 outline-none transition placeholder:text-muted/65 focus:border-source focus:ring-3 focus:ring-source/10"
          placeholder="Paste the real source document text here…"
        />
        <FieldError
          id="raw-text-error"
          message={state.fieldErrors?.raw_text}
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

      <div className="flex flex-col-reverse gap-3 border-t border-line pt-6 sm:flex-row sm:items-center sm:justify-between">
        <p className="max-w-xl text-xs leading-5 text-muted">
          Save only persists the SourceDocument. It does not call an LLM or
          start extraction.
        </p>
        <button
          type="submit"
          disabled={pending}
          className="inline-flex min-h-11 items-center justify-center rounded-xl bg-ink px-5 text-sm font-semibold text-panel transition hover:bg-support focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink disabled:cursor-wait disabled:opacity-60"
        >
          {pending ? "Saving source…" : "Save source"}
        </button>
      </div>
    </form>
  );
}
