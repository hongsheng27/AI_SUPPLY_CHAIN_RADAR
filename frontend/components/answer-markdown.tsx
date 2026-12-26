import { createContext, use } from "react";
import Markdown, { type Components } from "react-markdown";

// The citation whose source is open, and how to open another.
export const CitationContext = createContext<{
  chosen: number | null;
  onChoose: (number: number, mark: number) => void;
}>({ chosen: null, onChoose: () => {} });

export function SourceNumber({
  active,
  children,
}: {
  active: boolean;
  children: React.ReactNode;
}) {
  return (
    <span
      className={`inline-flex h-5 min-w-5 items-center justify-center rounded-[3px] px-1 font-sans text-[0.8125rem] font-bold leading-none ${
        active ? "bg-ink text-white" : "bg-[#dfe7ef] group-hover:bg-[#c5d2df]"
      }`}
    >
      {children}
    </span>
  );
}

function Citation({ number, mark }: { number: number; mark: number }) {
  const { chosen, onChoose } = use(CitationContext);
  const active = chosen === mark;

  return (
    <button
      type="button"
      data-mark={mark}
      aria-label={`Show source ${number}`}
      aria-pressed={active}
      onClick={() => onChoose(number, mark)}
      className="group -mr-0.5 inline-flex h-[26px] min-w-[26px] items-center justify-center align-[1px] leading-none"
    >
      <SourceNumber active={active}>{number}</SourceNumber>
    </button>
  );
}

const components: Components = {
  h1: ({ children }) => <h2 className="heading">{children}</h2>,
  h2: ({ children }) => <h2 className="heading">{children}</h2>,
  h3: ({ children }) => <h3 className="font-extrabold">{children}</h3>,
  p: ({ children }) => (
    <p className="text-[1.1875rem] leading-[1.68] text-pretty">{children}</p>
  ),
  ul: ({ children }) => (
    <ul className="list-disc space-y-2 pl-6 text-[1.1875rem] leading-[1.6]">
      {children}
    </ul>
  ),
  ol: ({ children }) => (
    <ol className="list-decimal space-y-2 pl-6 text-[1.1875rem] leading-[1.6]">
      {children}
    </ol>
  ),
  blockquote: ({ children }) => (
    <blockquote className="border-l-3 border-line pl-4">{children}</blockquote>
  ),
  a: ({ href, children }) => {
    // The links that lib/ask-answer.ts makes of the model's marks.
    const [, number, mark] = /^#source-(\d+)-(\d+)$/.exec(href ?? "") ?? [];
    if (number) return <Citation number={Number(number)} mark={Number(mark)} />;
    return (
      <a href={href} target="_blank" rel="noreferrer" className="link">
        {children}
      </a>
    );
  },
  hr: () => <hr className="border-line" />,
};

// A short first paragraph is the answer in brief, so it is set larger.
const LEAD = 260;

export function AnswerMarkdown({ children }: { children: string }) {
  const first = children.trimStart().split(/\n\s*\n/, 1)[0];
  const lead = first.length <= LEAD && !/^([#>*+-]|\d+\.)/.test(first);

  return (
    <div
      className={`space-y-5 ${
        lead
          ? "[&>p:first-child]:text-[1.4375rem] [&>p:first-child]:font-bold [&>p:first-child]:leading-[1.38] [&>p:first-child]:tracking-[-0.01em]"
          : ""
      }`}
    >
      <Markdown components={components}>{children}</Markdown>
    </div>
  );
}
