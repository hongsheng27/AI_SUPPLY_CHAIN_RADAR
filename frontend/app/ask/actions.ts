"use server";

import { fetchSource } from "@/lib/api/sources";
import {
  askWithEvidence,
  describeApiRequestError,
  fetchCompanies,
  fetchNodes,
} from "@/lib/api/workspace";
import { readAnswer, type AskAnswer } from "@/lib/ask-answer";

export type AskFormState =
  | { status: "idle" }
  | { status: "error"; message: string }
  | { status: "success"; answer: AskAnswer };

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
    const started = Date.now();
    const response = await askWithEvidence(question);
    const seconds = Math.max(1, Math.round((Date.now() - started) / 1000));

    // Read from the database, to show each quote where it stands and to link
    // the names. The answer has been paid for, so it is shown without these
    // when they cannot be read.
    const { retrieved_chunks, citations } = response.result;
    const ids = new Set(
      [...retrieved_chunks, ...citations].map(
        ({ source_document_id }) => source_document_id,
      ),
    );
    const [documents, companies, nodes] = await Promise.all([
      Promise.all([...ids].map((id) => fetchSource(id).catch(() => null))),
      fetchCompanies().catch(() => ({ items: [] })),
      fetchNodes().catch(() => ({ items: [] })),
    ]);

    return {
      status: "success",
      answer: readAnswer(
        response,
        new Map(
          documents.flatMap((document) =>
            document ? [[document.id, document]] : [],
          ),
        ),
        { companies: companies.items, steps: nodes.items },
        seconds,
      ),
    };
  } catch (error) {
    return {
      status: "error",
      message: `No answer came back: ${describeApiRequestError(error)}`,
    };
  }
}
