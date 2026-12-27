"use client";

import Link from "next/link";
import {
  startTransition,
  useActionState,
  useEffect,
  useEffectEvent,
  useRef,
  useState,
} from "react";

import { askAction, type AskFormState } from "@/app/ask/actions";
import {
  AnswerMarkdown,
  CitationContext,
  SourceNumber,
} from "@/components/answer-markdown";
import { AskForm, takeQuestionToAsk } from "@/components/ask-form";
import { LinkLine } from "@/components/link-line";
import { PageHead, plural, providerName } from "@/components/workspace-ui";
import type { ProviderCapabilities } from "@/lib/api/workspace-contract";
import type {
  AnswerSource,
  AskAnswer,
  ChainPlace,
  ChainRow,
} from "@/lib/ask-answer";
import { formatDate } from "@/lib/timeline";

const EXAMPLES = [
  "What role does Unimicron play in the ABF substrate supply chain?",
  "What limits CoWoS capacity right now?",
  "Which steps depend on high-bandwidth memory?",
];

function Place({ place }: { place: ChainPlace }) {
  if (!place.href) return <b>{place.name}</b>;
  return (
    <Link href={place.href} className="link font-bold">
      {place.name}
    </Link>
  );
}

function Arrow() {
  return (
    <svg aria-hidden viewBox="0 0 34 10" className="h-2.5 w-[34px] shrink-0">
      <path d="M0 5H26" stroke="currentColor" strokeWidth="1.5" />
      <path d="M25 0L34 5L25 10Z" fill="currentColor" />
    </svg>
  );
}

function Chain({ rows }: { rows: ChainRow[] }) {
  return (
    <ul className="space-y-1.5 text-[1.0625rem]">
      {rows.map(({ company, step, supplies }) => (
        <li
          key={`${company.name} ${step.name}`}
          className="flex flex-wrap items-center gap-x-3 gap-y-1"
        >
          <Place place={company} />
          <span className="text-muted">works in</span>
          <Arrow />
          <Place place={step} />
          {supplies ? (
            <>
              <span className="text-muted">which supplies</span>
              <Arrow />
              <Place place={supplies} />
            </>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

function SourceItem({
  source,
  open,
  onOpen,
}: {
  source: AnswerSource;
  open: boolean;
  onOpen: () => void;
}) {
  return (
    <li className="border-t border-[#b9c8d6] py-3.5 first:border-t-0">
      <button
        type="button"
        aria-expanded={open}
        onClick={onOpen}
        className="group flex min-h-11 w-full items-center gap-3 text-left"
      >
        <span data-source={source.number} className="flex shrink-0">
          <SourceNumber active={open}>{source.number}</SourceNumber>
        </span>
        <span
          className={`flex-1 leading-snug ${open ? "font-extrabold" : "font-medium"}`}
        >
          {source.title}
        </span>
        <span className="shrink-0 text-sm text-[#4d5660]">
          {source.published_at ? formatDate(source.published_at) : ""}
        </span>
      </button>
      {open ? (
        <div className="space-y-3 pb-1 pl-8 pt-1.5">
          {source.passages.map(({ text, context }) => (
            <div key={text}>
              <p className="whitespace-pre-line font-serif text-[1.1875rem] leading-[1.6]">
                {context ? (
                  <>
                    <span className="text-[#5f666f]">{context.before}</span>{" "}
                    <mark>{text}</mark>{" "}
                    <span className="text-[#5f666f]">{context.after}</span>
                  </>
                ) : (
                  text
                )}
              </p>
              {context ? null : (
                <p className="mt-1 text-sm text-[#4d5660]">
                  The document does not have these exact words.
                </p>
              )}
            </div>
          ))}
          {source.passages.length ? null : (
            <p>The answer names this document without quoting it.</p>
          )}
          <Link
            href={`/sources/${source.documentId}`}
            className="link inline-block text-[0.9375rem] font-semibold"
          >
            Open the document
          </Link>
        </div>
      ) : null}
    </li>
  );
}

function Facts({ answer }: { answer: AskAnswer }) {
  const { facts } = answer;
  const rows = [
    ["Models", [facts.models]],
    ["Companies recognised", facts.companies],
    ["Graph links used", facts.links],
    ["Passages read", facts.passages],
  ] as const;

  return (
    <details className="wrap py-5">
      <summary className="text-[0.9375rem] text-muted">
        Answered in {plural(answer.seconds, "second")} with {answer.confidence}{" "}
        confidence. <span className="link">How it was found</span>
      </summary>
      <dl className="mt-4 grid max-w-4xl gap-x-8 gap-y-3 text-[0.9375rem] sm:grid-cols-[12rem_minmax(0,1fr)]">
        {rows.map(([name, values]) => (
          <div key={name} className="contents">
            <dt className="font-bold">{name}</dt>
            <dd>
              {values.length
                ? values.map((value, index) => (
                    <p key={index}>{value.replaceAll("_", " ")}</p>
                  ))
                : "None"}
            </dd>
          </div>
        ))}
      </dl>
    </details>
  );
}

function Answer({
  answer,
  onAsk,
}: {
  answer: AskAnswer;
  onAsk: (question: string) => void;
}) {
  const areaRef = useRef<HTMLDivElement>(null);
  const [chosen, setChosen] = useState(() => {
    const first = answer.sources.at(0);
    return first ? { number: first.number, mark: first.firstMark } : null;
  });

  function follow(number: number, mark: number) {
    setChosen({ number, mark });
    const source = areaRef.current?.querySelector(`[data-source="${number}"]`);
    const text = areaRef.current?.querySelector("[data-answer]");
    // Below the text on a narrow screen, where the line cannot reach it.
    if (
      source &&
      text &&
      source.getBoundingClientRect().top > text.getBoundingClientRect().bottom
    ) {
      source.scrollIntoView({ block: "center" });
    }
  }

  return (
    <>
      <PageHead title={answer.question}>
        {answer.chain.length ? <Chain rows={answer.chain} /> : null}
      </PageHead>

      <div
        ref={areaRef}
        className="relative grid border-y border-ink lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]"
      >
        <article
          data-answer
          className="flex flex-col gap-7 pb-9 pl-[max(clamp(1rem,4vw,3.5rem),calc((100vw-87.5rem)/2))] pr-4 pt-8 lg:pr-14"
        >
          <CitationContext
            value={{ chosen: chosen?.mark ?? null, onChoose: follow }}
          >
            <AnswerMarkdown>{answer.text}</AnswerMarkdown>
          </CitationContext>

          {answer.missing.length ? (
            <div className="border-t border-line pt-5">
              <h2 className="heading">What the documents do not say</h2>
              <ul className="mt-2 list-disc space-y-1.5 pl-5 text-[1.0625rem] text-muted">
                {answer.missing.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          ) : null}

          <AskForm
            label="Ask something else"
            placeholder={EXAMPLES[1]}
            action={onAsk}
          />
        </article>

        <aside
          aria-label="Sources"
          className="sheet pb-7 pl-4 pr-[max(clamp(1rem,4vw,3.5rem),calc((100vw-87.5rem)/2))] pt-4 max-lg:border-t max-lg:border-ink max-lg:pl-[clamp(1rem,4vw,3.5rem)] lg:pl-10"
        >
          {answer.sources.length ? (
            <ol>
              {answer.sources.map((source) => (
                <SourceItem
                  key={source.number}
                  source={source}
                  open={source.number === chosen?.number}
                  onOpen={() =>
                    setChosen({ number: source.number, mark: source.firstMark })
                  }
                />
              ))}
            </ol>
          ) : (
            <p className="py-3">
              No document was quoted, so there is nothing to check this answer
              against.
            </p>
          )}
        </aside>

        {chosen && chosen.mark !== null ? (
          <LinkLine
            areaRef={areaRef}
            from={`[data-mark="${chosen.mark}"]`}
            to={`[data-source="${chosen.number}"]`}
            rail="[data-answer]"
            past={-30}
          />
        ) : null}
      </div>

      <Facts answer={answer} />
    </>
  );
}

export function AskWorkspace({
  capabilities,
  initialQuestion,
}: {
  capabilities: ProviderCapabilities;
  initialQuestion: string;
}) {
  const [state, submit, pending] = useActionState<AskFormState, FormData>(
    askAction,
    { status: "idle" },
  );
  const [question, setQuestion] = useState(initialQuestion);

  function send(text: string) {
    const formData = new FormData();
    formData.set("question", text);
    startTransition(() => submit(formData));
  }

  function ask(text: string) {
    setQuestion(text);
    send(text);
    window.scrollTo({ top: 0 });
  }

  // The same question is already in the address, and so in `initialQuestion`.
  const askOnArrival = useEffectEvent(() => {
    const sent = takeQuestionToAsk();
    if (sent) send(sent);
  });
  useEffect(() => askOnArrival(), []);

  if (pending) {
    return (
      <>
        <PageHead title={question} />
        <div role="status" className="sheet wrap min-h-80 border-y border-ink py-9">
          <p className="heading animate-pulse">Reading the documents…</p>
          <p className="mt-2 text-muted">This usually takes about ten seconds.</p>
        </div>
      </>
    );
  }

  if (state.status === "success") {
    return <Answer answer={state.answer} onAsk={ask} />;
  }

  return (
    <>
      <PageHead title="Ask the documents">
        <p className="text-lg text-muted">
          The answer uses only what the stored documents say, and shows the
          sentence behind each claim.
        </p>
      </PageHead>
      <section className="sheet wrap border-y border-ink py-9">
        <div className="max-w-3xl">
          <AskForm
            key={question}
            label="Your question"
            placeholder={EXAMPLES[0]}
            initial={question}
            action={ask}
          />
          {state.status === "error" ? (
            <p role="alert" className="notice notice-against mt-4 bg-paper">
              {state.message}
            </p>
          ) : null}
          <h2 className="mt-7 text-[0.9375rem] font-bold">For example</h2>
          <ul className="mt-1.5 space-y-1.5">
            {EXAMPLES.map((example) => (
              <li key={example}>
                <button
                  type="button"
                  onClick={() => setQuestion(example)}
                  className="link text-left"
                >
                  {example}
                </button>
              </li>
            ))}
          </ul>
        </div>
      </section>
      <p className="wrap py-5 text-sm text-muted">
        Each question calls {providerName(capabilities.embedding_provider)} for the search and{" "}
        {providerName(capabilities.llm_provider)} for the answer. Opening this page calls
        neither.
      </p>
    </>
  );
}
