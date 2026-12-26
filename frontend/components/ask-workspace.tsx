"use client";

import Link from "next/link";
import { useActionState } from "react";

import { askAction } from "@/app/ask/actions";
import { AnswerMarkdown } from "@/components/answer-markdown";
import type {
  AskFormState,
  ProviderCapabilities,
} from "@/lib/api/workspace-contract";
import { formatEnum } from "@/components/workspace-ui";

const initialState: AskFormState = {
  status: "idle",
  message: "",
};

export function AskWorkspace({
  capabilities,
}: {
  capabilities: ProviderCapabilities;
}) {
  const [state, formAction, pending] = useActionState(
    askAction,
    initialState,
  );
  const result = state.response?.result;

  return (
    <div className="mt-8 grid gap-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(340px,0.65fr)]">
      <div className="space-y-6">
        <form
          action={formAction}
          className="rounded-3xl border border-line bg-panel p-6 sm:p-8"
        >
          <label htmlFor="question" className="text-sm font-semibold">
            Research question
          </label>
          <p className="mt-2 text-xs leading-5 text-muted">
            Configured providers: embedding{" "}
            <strong>{capabilities.embedding_provider}</strong>, LLM{" "}
            <strong>{capabilities.llm_provider}</strong>. Opening this page
            never calls either provider.
          </p>
          <textarea
            id="question"
            name="question"
            required
            maxLength={2_000}
            rows={5}
            defaultValue={result?.question}
            placeholder="What evidence suggests TSMC is expanding advanced packaging capacity?"
            className="mt-4 w-full resize-y rounded-2xl border border-line bg-canvas/55 px-4 py-3 text-sm leading-6 outline-none focus:border-source"
          />
          {state.status === "error" ? (
            <p role="alert" className="mt-3 text-sm text-weaken">
              {state.message}
            </p>
          ) : null}
          <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
            <span className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
              Explicit provider action
            </span>
            <button
              type="submit"
              disabled={pending}
              className="rounded-xl bg-ink px-5 py-3 text-sm font-semibold text-panel disabled:cursor-wait disabled:opacity-60"
            >
              {pending
                ? "Retrieving and answering…"
                : `Ask with evidence · ${capabilities.llm_provider}`}
            </button>
          </div>
        </form>

        {result ? (
          <section className="rounded-3xl border border-line bg-panel p-6 sm:p-8">
            <div className="flex flex-wrap items-center gap-2">
              <span className="semantic-chip semantic-chip--support">
                Confidence · {result.confidence}
              </span>
              <span className="font-mono text-[10px] uppercase tracking-[0.1em] text-muted">
                {state.response?.provider_mode}
              </span>
            </div>
            <h2 className="mt-5 text-2xl font-semibold">Answer</h2>
            <AnswerMarkdown>{result.answer}</AnswerMarkdown>

            <div className="mt-7 border-t border-line pt-6">
              <h3 className="text-sm font-semibold">Citations</h3>
              {result.citations.length ? (
                <div className="mt-4 space-y-3">
                  {result.citations.map((citation, index) => (
                    <article
                      // An answer can quote one passage twice, so the ids repeat.
                      key={`${citation.source_document_id}-${citation.chunk_id}-${index}`}
                      className="rounded-2xl border border-source/20 bg-source/5 p-4"
                    >
                      <Link
                        href={`/sources/${citation.source_document_id}`}
                        className="text-sm font-semibold text-source hover:underline"
                      >
                        {citation.title} →
                      </Link>
                      <p className="mt-2 text-xs leading-6 text-muted">
                        {citation.excerpt}
                      </p>
                      <p className="mt-2 font-mono text-[9px] uppercase tracking-[0.1em] text-muted">
                        Source #{citation.source_document_id} · Chunk #
                        {citation.chunk_id}
                      </p>
                    </article>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-sm text-missing">
                  No valid source citations were returned.
                </p>
              )}
            </div>
          </section>
        ) : (
          <div className="rounded-3xl border border-dashed border-line bg-panel/55 p-10 text-center">
            <p className="eyebrow">No answer generated</p>
            <p className="mt-3 text-sm text-muted">
              Submit a question to run the existing graph-guided RAG service.
            </p>
          </div>
        )}
      </div>

      <aside className="space-y-5">
        <div className="rounded-3xl border border-line bg-panel p-6">
          <p className="eyebrow">Missing information</p>
          {result?.missing_information.length ? (
            <ul className="mt-4 space-y-3 text-sm leading-6">
              {result.missing_information.map((item) => (
                <li key={item} className="flex gap-3">
                  <span className="text-missing">○</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-sm leading-6 text-muted">
              Missing information appears here after a response.
            </p>
          )}
        </div>

        <div className="rounded-3xl border border-line bg-[#e8eee7] p-6">
          <p className="eyebrow">Why this answer</p>
          <p className="mt-3 text-xs leading-5 text-muted">
            System trace—not hidden chain-of-thought.
          </p>
          {result ? (
            <dl className="mt-5 space-y-5 text-sm">
              <div>
                <dt className="text-xs text-muted">Detected companies</dt>
                <dd className="mt-1 space-y-1 font-semibold">
                  {result.why_this_answer.detected_companies.length
                    ? result.why_this_answer.detected_companies.map(
                        (company) => <p key={company}>{company}</p>,
                      )
                    : "None"}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted">Graph context</dt>
                <dd className="mt-2 space-y-2">
                  {result.why_this_answer.graph_context_used.length
                    ? result.why_this_answer.graph_context_used.map(
                        (item) => (
                          <p key={item}>{formatEnum(item)}</p>
                        ),
                      )
                    : "No stored graph relationship used."}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted">Retrieved chunks</dt>
                <dd className="mt-1 font-mono text-xs">
                  {result.why_this_answer.chunks_used.length
                    ? result.why_this_answer.chunks_used
                        .map((id) => `#${id}`)
                        .join(", ")
                    : "None"}
                </dd>
              </div>
            </dl>
          ) : null}
        </div>
      </aside>
    </div>
  );
}
