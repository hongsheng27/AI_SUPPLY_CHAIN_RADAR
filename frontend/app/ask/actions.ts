"use server";

import type { AskFormState } from "@/lib/api/workspace-contract";
import {
  askWithEvidence,
  describeApiRequestError,
} from "@/lib/api/workspace";

export async function askAction(
  _previousState: AskFormState,
  formData: FormData,
): Promise<AskFormState> {
  const value = formData.get("question");
  const question = typeof value === "string" ? value.trim() : "";
  if (question.length < 3) {
    return {
      status: "error",
      message: "Enter a question with at least three characters.",
    };
  }
  if (question.length > 2_000) {
    return {
      status: "error",
      message: "Keep the question under 2,000 characters.",
    };
  }
  try {
    const response = await askWithEvidence(question);
    return {
      status: "success",
      message: "Answer generated from retrieved corpus evidence.",
      response,
    };
  } catch (error) {
    return {
      status: "error",
      message: `Ask failed: ${describeApiRequestError(error)}`,
    };
  }
}
