"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import {
  createThesis,
  decomposeThesis,
  ThesisRequestError,
} from "@/lib/api/workspace";
import {
  THESIS_NARRATIVE_MAX_LENGTH,
  THESIS_NARRATIVE_MIN_LENGTH,
  type ThesisNarrativeFormState,
} from "@/lib/api/workspace-contract";

function describe(error: unknown) {
  return error instanceof ThesisRequestError
    ? error.message
    : "The API could not be reached.";
}

// Screen 1 of week-10.md §2.4: one click that creates the thesis and then
// decomposes it. Two API calls rather than one, so a failed decomposition still
// leaves the draft, and the narrative, saved.
export async function createAndDecomposeThesisAction(
  previousState: ThesisNarrativeFormState,
  formData: FormData,
): Promise<ThesisNarrativeFormState> {
  void previousState;

  // Checked again here: an action is a public endpoint, whatever the form did.
  const value = formData.get("raw_narrative");
  const narrative = typeof value === "string" ? value.trim() : "";

  if (
    narrative.length < THESIS_NARRATIVE_MIN_LENGTH ||
    narrative.length > THESIS_NARRATIVE_MAX_LENGTH
  ) {
    return {
      status: "error",
      message: `The narrative must be ${THESIS_NARRATIVE_MIN_LENGTH} to ${THESIS_NARRATIVE_MAX_LENGTH} characters.`,
    };
  }

  let thesisId: number;

  try {
    thesisId = (await createThesis(narrative)).id;
  } catch (error) {
    return {
      status: "error",
      message: `The thesis was not created: ${describe(error)}`,
    };
  }

  revalidatePath("/theses");

  try {
    await decomposeThesis(thesisId);
  } catch (error) {
    return {
      status: "decompose_failed",
      message: describe(error),
      thesisId,
    };
  }

  revalidatePath(`/theses/${thesisId}`);
  // Outside the try blocks: redirect works by throwing.
  redirect(`/theses/${thesisId}`);
}
