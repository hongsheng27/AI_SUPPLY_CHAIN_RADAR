"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import type { ReportFormState } from "@/lib/api/workspace-contract";
import { generateReport } from "@/lib/api/workspace";

export async function generateReportAction(
  _previousState: ReportFormState,
  formData: FormData,
): Promise<ReportFormState> {
  const startDate = formData.get("start_date");
  const endDate = formData.get("end_date");
  if (
    typeof startDate !== "string" ||
    typeof endDate !== "string" ||
    !startDate ||
    !endDate
  ) {
    return {
      status: "error",
      message: "Choose both a start date and an end date.",
    };
  }
  let report;
  try {
    report = await generateReport(startDate, endDate);
  } catch {
    return {
      status: "error",
      message:
        "The deterministic report could not be generated. Check the date range and API.",
    };
  }
  revalidatePath("/reports");
  revalidatePath("/");
  redirect(`/reports/${report.id}`);
}
