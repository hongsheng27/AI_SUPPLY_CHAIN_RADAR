"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useRef } from "react";

import { SourceNumber } from "@/components/answer-markdown";
import { LinkLine } from "@/components/link-line";
import { Ratings, type SignalTags, ToneTag } from "@/components/signal-tags";
import type { Paragraph } from "@/lib/quotes";

// Without an id, the model named it but the graph does not have it.
export type Named = { id: number | null; name: string };

export type DocumentNote = {
  id: number;
  number: number;
  // "Capacity expansion"
  type: string;
  step: Named | null;
  company: Named | null;
  summary: string;
  quote: string | null;
  // Whether the text has the quote word for word.
  found: boolean;
  tags: SignalTags;
  // Where a thesis uses it.
  uses: { side: "for" | "against"; href: string; text: string }[];
};

function About({ path, named }: { path: string; named: Named | null }) {
  if (!named) return null;
  return (
    <>
      ,{" "}
      {named.id === null ? (
        named.name
      ) : (
        <Link href={`${path}/${named.id}`} className="link">
          {named.name}
        </Link>
      )}
    </>
  );
}

function Note({
  note,
  active,
  onChoose,
}: {
  note: DocumentNote;
  active: boolean;
  onChoose: () => void;
}) {
  return (
    <li
      id={`signal-${note.id}`}
      className="grid scroll-mt-40 grid-cols-[2rem_minmax(0,1fr)] gap-x-2"
    >
      <div data-note={note.id} className="flex h-fit w-fit">
        <SourceNumber active={active}>{note.number}</SourceNumber>
      </div>
      <div>
        <p className="text-sm text-muted">
          <ToneTag tone={note.tags.sentiment} /> {note.type}
          <About path="/nodes" named={note.step} />
          <About path="/companies" named={note.company} />
        </p>
        <button
          type="button"
          aria-pressed={active}
          onClick={onChoose}
          className={`mt-0.5 text-left leading-snug underline-offset-4 hover:underline ${
            active ? "font-extrabold" : "font-semibold"
          }`}
        >
          {note.summary}
        </button>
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
        {active ? (
          <Ratings
            tags={note.tags}
            className="mt-2 grid gap-x-6 sm:grid-cols-2"
          />
        ) : null}
      </div>
    </li>
  );
}

// The document as it was stored, with what the model took from it in the
// margin. The chosen signal is kept in the address, so other pages can link to
// a sentence.
export function AnnotatedDocument({
  paragraphs,
  notes,
}: {
  paragraphs: Paragraph[];
  notes: DocumentNote[];
}) {
  const areaRef = useRef<HTMLDivElement>(null);
  const chosen = Number(useSearchParams().get("signal"));
  const missing = notes.filter(({ found }) => !found);
  const noteOf = new Map(notes.map((note) => [note.id, note]));
  const lastSegment = new Map<number, string>();
  paragraphs.forEach(({ segments }, row) =>
    segments.forEach(({ ids }, index) =>
      ids.forEach((id) => lastSegment.set(id, `${row}-${index}`)),
    ),
  );

  const choose = (id: number) =>
    window.history.replaceState(null, "", `?view=text&signal=${id}`);

  return (
    <>
      <div className="wrap">
        <div
          ref={areaRef}
          className="relative pb-12 pt-6"
        >
          <div className="grid gap-x-16 text-[0.9375rem] font-bold lg:grid-cols-[minmax(0,40rem)_minmax(0,1fr)]">
            <h2 data-rail>What the document says</h2>
            {notes.length > missing.length ? (
              <h2 className="pl-10 max-lg:hidden">
                What the model took from it
              </h2>
            ) : null}
          </div>
          {paragraphs.map(({ segments, starts }, row) => (
            <div
              key={row}
              className="mt-5 grid gap-x-16 gap-y-3 lg:grid-cols-[minmax(0,40rem)_minmax(0,1fr)]"
            >
              <p className="break-words font-serif text-[1.1875rem] leading-[1.62]">
                {segments.map(({ text, ids }, index) => {
                  if (!ids.length) return <span key={index}>{text}</span>;
                  const active = ids.includes(chosen);
                  const ending = ids.filter(
                    (id) => lastSegment.get(id) === `${row}-${index}`,
                  );
                  return (
                    <span key={index}>
                      <mark
                        data-quote={ids.join(" ")}
                        // The note is the button for this; here it is a
                        // shortcut. Where quotes overlap, each click takes the
                        // next one.
                        onClick={() =>
                          choose(ids[(ids.indexOf(chosen) + 1) % ids.length])
                        }
                        className={`cursor-pointer ${
                          active ? "" : "[--marker:255_243_178]"
                        }`}
                      >
                        {text}
                      </mark>
                      {ending.map((id) => (
                        <sup
                          key={id}
                          className="ml-0.5 font-sans text-xs font-bold"
                        >
                          {noteOf.get(id)?.number}
                        </sup>
                      ))}
                    </span>
                  );
                })}
              </p>
              {starts.length ? (
                <ol className="space-y-4 border-l-3 border-line pl-3 pt-0.5 lg:border-0 lg:pl-0">
                  {starts.flatMap((id) => {
                    const note = noteOf.get(id);
                    return note ? (
                      <Note
                        key={id}
                        note={note}
                        active={id === chosen}
                        onChoose={() => choose(id)}
                      />
                    ) : (
                      []
                    );
                  })}
                </ol>
              ) : null}
            </div>
          ))}
          {noteOf.get(chosen)?.found ? (
            <LinkLine
              areaRef={areaRef}
              from={`[data-quote~="${chosen}"]`}
              to={`[data-note="${chosen}"]`}
              rail="[data-rail]"
              past={28}
            />
          ) : null}
        </div>
      </div>

      {missing.length ? (
        <section className="wrap pb-10">
          <div className="border-t border-ink pt-6">
            <h2 className="heading">Not found word for word in the text</h2>
            <p className="mt-1 max-w-2xl text-muted">
              The model gave these signals, but the document does not have the
              words it quoted.
            </p>
            <ol className="mt-5 max-w-3xl space-y-5">
              {missing.map((note) => (
                <Note
                  key={note.id}
                  note={note}
                  active={note.id === chosen}
                  onChoose={() => choose(note.id)}
                />
              ))}
            </ol>
          </div>
        </section>
      ) : null}
    </>
  );
}
