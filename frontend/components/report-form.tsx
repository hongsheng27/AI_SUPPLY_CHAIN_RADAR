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
    <form action={formAction} className="self-start border-t border-ink pt-5">
      <h2 className="heading">Write a report</h2>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <label className="font-semibold">
          From
          <input
            name="start_date"
            type="date"
            required
            defaultValue={defaultStartDate}
            className="field mt-1.5"
          />
        </label>
        <label className="font-semibold">
          To
          <input
            name="end_date"
            type="date"
            required
            defaultValue={defaultEndDate}
            className="field mt-1.5"
          />
        </label>
      </div>
      {state.status === "error" ? (
        <p role="alert" className="notice notice-against mt-4">
          {state.message}
        </p>
      ) : null}
      <button type="submit" disabled={pending} className="btn btn-ink mt-5">
        {pending ? "Writing…" : "Write the report"}
      </button>
    </form>
  );
}
