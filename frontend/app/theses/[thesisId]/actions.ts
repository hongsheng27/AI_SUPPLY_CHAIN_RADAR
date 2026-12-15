"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import {
  confirmThesis,
  decomposeThesis,
  mapThesisEvidence,
  ThesisRequestError,
} from "@/lib/api/workspace";
import type { MapEvidenceStepResult } from "@/lib/api/workspace-contract";

export type ThesisDraftActionState = {
  status: "idle" | "error";
  message: string;
};

function describe(error: unknown) {
  return error instanceof ThesisRequestError
    ? error.message
    : "The API could not be reached.";
}

// The id is bound in the browser, so it arrives like any other input.
function isThesisId(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value > 0;
}

// The model's node names that matched no node ride in the URL: the API returns
// them with the decomposition but does not store them.
function thesisPath(thesisId: number, unmatchedNodeNames: string[]) {
  const query = new URLSearchParams(
    unmatchedNodeNames.map((name) => ["unmatched", name]),
  ).toString();

  return query ? `/theses/${thesisId}?${query}` : `/theses/${thesisId}`;
}

const invalidThesis: ThesisDraftActionState = {
  status: "error",
  message: "This thesis id is not valid.",
};

// Screen 2 of week-10.md §2.4. The API replaces every assumption and the title
// only after the model's output passes validation, so a failure leaves the
// draft as it was.
export async function redecomposeThesisAction(
  thesisId: number,
  previousState: ThesisDraftActionState,
  formData: FormData,
): Promise<ThesisDraftActionState> {
  void previousState;
  void formData;

  if (!isThesisId(thesisId)) return invalidThesis;

  let unmatchedNodeNames: string[];

  try {
    unmatchedNodeNames = (await decomposeThesis(thesisId))
      .unmatched_node_names;
  } catch (error) {
    return {
      status: "error",
      message: `The decomposition failed, so the draft is unchanged: ${describe(error)}`,
    };
  }

  revalidatePath("/theses");
  revalidatePath(`/theses/${thesisId}`);
  // Outside the try block: redirect works by throwing.
  redirect(thesisPath(thesisId, unmatchedNodeNames));
}

// Only the user's click confirms a thesis; the model never does. The title is
// sent only when the user changed it, so an unedited form never writes back a
// title the user did not choose.
export async function confirmThesisAction(
  thesisId: number,
  originalTitle: string,
  previousState: ThesisDraftActionState,
  formData: FormData,
): Promise<ThesisDraftActionState> {
  void previousState;

  if (!isThesisId(thesisId)) return invalidThesis;

  const value = formData.get("title");
  const title = typeof value === "string" ? value.trim() : "";

  if (!title) {
    return { status: "error", message: "The title cannot be blank." };
  }

  const unchanged =
    typeof originalTitle === "string" && title === originalTitle.trim();

  try {
    await confirmThesis(thesisId, unchanged ? undefined : title);
  } catch (error) {
    return {
      status: "error",
      message: `The thesis was not confirmed: ${describe(error)}`,
    };
  }

  revalidatePath("/theses");
  revalidatePath(`/theses/${thesisId}`);
  redirect(`/theses/${thesisId}`);
}

// One step of a mapping run (week-10.md §2.5): without a run id it opens a
// run, with one it judges the next pairs. The page calls it again until the
// phase is done, one step per request, as the batch source operations do. A
// failure comes back as a message rather than a throw, so the page can stop
// the loop and say why; the run stays open on the server and can continue.
export async function mapEvidenceStepAction(
  thesisId: number,
  runId: number | null,
): Promise<MapEvidenceStepResult> {
  if (!isThesisId(thesisId)) {
    return { response: null, error_message: invalidThesis.message };
  }

  // Bound in the browser too, so it is checked like the thesis id.
  if (runId !== null && !isThesisId(runId)) {
    return { response: null, error_message: "This run id is not valid." };
  }

  try {
    return {
      response: await mapThesisEvidence(thesisId, runId),
      error_message: null,
    };
  } catch (error) {
    return { response: null, error_message: describe(error) };
  }
}
