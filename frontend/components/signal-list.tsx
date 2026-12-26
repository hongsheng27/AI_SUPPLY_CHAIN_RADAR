import Link from "next/link";

import type { DocumentNote } from "@/components/annotated-document";
import { SourceNumber } from "@/components/answer-markdown";
import { About, SignalEntry } from "@/components/signal-entry";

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
          className="grid scroll-mt-20 grid-cols-[1.75rem_minmax(0,1fr)] gap-x-3 border-t border-line py-6 lg:gap-x-5"
        >
          <span className="pt-px">
            <SourceNumber active={note.id === chosen}>{note.number}</SourceNumber>
          </span>
          <SignalEntry
            type={note.type}
            summary={note.summary}
            quote={note.quote}
            tags={note.tags}
          >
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
          </SignalEntry>
        </li>
      ))}
    </ol>
  );
}
