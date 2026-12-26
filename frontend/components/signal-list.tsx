import Link from "next/link";

import type { DocumentNote, Named } from "@/components/annotated-document";
import { SourceNumber } from "@/components/answer-markdown";
import { Ratings, ToneTag, TypeTag } from "@/components/signal-tags";

// What a signal is about: linked, named by the model but not on the graph, or
// not named at all.
function About({
  what,
  path,
  named,
}: {
  what: string;
  path: string;
  named: Named | null;
}) {
  return (
    <div className="flex gap-2">
      <dt className="text-muted">{what}</dt>
      <dd>
        {named === null ? (
          <span className="text-muted">none named</span>
        ) : named.id === null ? (
          <>
            {named.name}
            <span className="text-muted">, not on the graph</span>
          </>
        ) : (
          <Link href={`${path}/${named.id}`} className="link font-semibold">
            {named.name}
          </Link>
        )}
      </dd>
    </div>
  );
}

// Every signal of a document with all its tags, in the order of the text.
export function SignalList({
  notes,
  chosen,
  onShow,
}: {
  notes: DocumentNote[];
  chosen: number;
  // Opens the text at a signal's words. Without a stored text there is none.
  onShow?: (id: number) => void;
}) {
  return (
    <ol className="pb-10">
      {notes.map((note) => (
        <li
          key={note.id}
          id={`signal-${note.id}`}
          className="grid scroll-mt-20 grid-cols-[1.75rem_minmax(0,1fr)] gap-x-3 gap-y-4 border-t border-line py-6 lg:grid-cols-[1.75rem_minmax(0,1fr)_16rem] lg:gap-x-5"
        >
          <span className="pt-px">
            <SourceNumber active={note.id === chosen}>{note.number}</SourceNumber>
          </span>
          <div className="max-w-[47rem]">
            <p className="flex flex-wrap gap-1.5">
              <TypeTag>{note.type}</TypeTag>
              <ToneTag tone={note.tags.sentiment} />
            </p>
            <p className="mt-2.5 text-[1.1875rem] font-bold leading-snug">
              {note.summary}
            </p>
            {note.quote ? (
              <blockquote className="mt-2 font-serif text-[1.0625rem] leading-relaxed">
                “{note.quote}”
              </blockquote>
            ) : (
              <p className="mt-2 text-muted">No quote was kept for this signal.</p>
            )}
            <dl className="mt-2.5 flex flex-wrap gap-x-7 gap-y-1 text-[0.9375rem]">
              <About what="Company" path="/companies" named={note.company} />
              <About what="Step" path="/nodes" named={note.step} />
            </dl>
            {note.uses.map(({ side, href, text }) => (
              <p key={href} className="mt-1 text-[0.9375rem] leading-snug">
                <b className={side === "for" ? "text-for" : "text-against"}>
                  {side === "for" ? "For" : "Against"}
                </b>{" "}
                <Link href={href} className="link">
                  {text}
                </Link>
              </p>
            ))}
            {onShow && note.found ? (
              <button
                type="button"
                onClick={() => onShow(note.id)}
                className="link mt-2.5 text-[0.9375rem] font-semibold"
              >
                Show it in the text
              </button>
            ) : null}
            {onShow && note.quote && !note.found ? (
              <p className="mt-2.5 text-[0.9375rem] text-muted">
                The document does not have these exact words.
              </p>
            ) : null}
          </div>
          <Ratings
            tags={note.tags}
            className="max-lg:col-start-2 max-lg:grid max-lg:gap-x-6 sm:max-lg:grid-cols-2"
          />
        </li>
      ))}
    </ol>
  );
}
