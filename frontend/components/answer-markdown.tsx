import Markdown, { type Components } from "react-markdown";


const components: Components = {
  h1: ({ children }) => (
    <h3 className="mt-7 text-xl font-semibold tracking-[-0.02em] first:mt-0">
      {children}
    </h3>
  ),
  h2: ({ children }) => (
    <h3 className="mt-7 text-lg font-semibold tracking-[-0.015em] first:mt-0">
      {children}
    </h3>
  ),
  h3: ({ children }) => (
    <h3 className="mt-6 text-base font-semibold first:mt-0">
      {children}
    </h3>
  ),
  p: ({ children }) => (
    <p className="mt-4 text-sm leading-7 first:mt-0">{children}</p>
  ),
  strong: ({ children }) => (
    <strong className="font-semibold text-ink">{children}</strong>
  ),
  ul: ({ children }) => (
    <ul className="mt-4 list-disc space-y-2 pl-5 text-sm leading-7 marker:text-source">
      {children}
    </ul>
  ),
  ol: ({ children }) => (
    <ol className="mt-4 list-decimal space-y-2 pl-5 text-sm leading-7 marker:font-semibold marker:text-source">
      {children}
    </ol>
  ),
  li: ({ children }) => <li className="pl-1">{children}</li>,
  blockquote: ({ children }) => (
    <blockquote className="mt-4 border-l-2 border-source/35 pl-4 text-muted">
      {children}
    </blockquote>
  ),
  a: ({ href, children }) => (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="font-semibold text-source underline-offset-4 hover:underline"
    >
      {children}
    </a>
  ),
  code: ({ children }) => (
    <code className="rounded bg-canvas px-1.5 py-0.5 font-mono text-[0.9em]">
      {children}
    </code>
  ),
  hr: () => <hr className="my-6 border-line" />,
};


export function AnswerMarkdown({
  children,
}: {
  children: string;
}) {
  return (
    <div className="mt-4">
      <Markdown components={components}>{children}</Markdown>
    </div>
  );
}
