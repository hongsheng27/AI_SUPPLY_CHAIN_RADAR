"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import {
  confirmThesis,
  decomposeThesis,
  ThesisRequestError,
} from "@/lib/api/workspace";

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
