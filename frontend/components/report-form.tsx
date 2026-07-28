"use client";

import { useActionState } from "react";

import { generateReportAction } from "@/app/reports/actions";
import type { ReportFormState } from "@/lib/api/workspace-contract";

const initialState: ReportFormState = {
  status: "idle",
  message: "",
};

export function ReportForm({
  defaultStartDate,
  defaultEndDate,
}: {
  defaultStartDate: string;
  defaultEndDate: string;
}) {
  const [state, formAction, pending] = useActionState(
    generateReportAction,
    initialState,
  );
  return (
    <form
      action={formAction}
      className="rounded-3xl border border-line bg-panel p-6"
    >
      <p className="eyebrow">Deterministic action</p>
      <h2 className="mt-3 text-xl font-semibold">
        Generate evidence snapshot
      </h2>
      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <label className="text-xs font-semibold">
          Start date
          <input
            name="start_date"
            type="date"
            required
            defaultValue={defaultStartDate}
            className="mt-2 w-full rounded-xl border border-line bg-canvas px-3 py-2 text-sm"
          />
        </label>
        <label className="text-xs font-semibold">
          End date
          <input
            name="end_date"
            type="date"
            required
            defaultValue={defaultEndDate}
            className="mt-2 w-full rounded-xl border border-line bg-canvas px-3 py-2 text-sm"
          />
        </label>
      </div>
      <p className="mt-4 text-xs leading-5 text-muted">
        SQL + deterministic template only. No embedding or LLM call.
      </p>
      {state.status === "error" ? (
        <p role="alert" className="mt-3 text-xs text-weaken">
          {state.message}
        </p>
      ) : null}
      <button
        type="submit"
        disabled={pending}
        className="mt-5 w-full rounded-xl bg-ink px-5 py-3 text-sm font-semibold text-panel disabled:cursor-wait disabled:opacity-60"
      >
        {pending ? "Generating report…" : "Generate report"}
      </button>
    </form>
  );
}
