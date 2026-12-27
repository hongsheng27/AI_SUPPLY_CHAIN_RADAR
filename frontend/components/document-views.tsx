"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";

import {
  AnnotatedDocument,
  type DocumentNote,
} from "@/components/annotated-document";
import { SignalList } from "@/components/signal-list";
import type { Paragraph } from "@/lib/quotes";

type View = "list" | "text";

// A document read in two ways: its signals with all their tags, or its text
// with the signals beside it. The view is kept in the address, like the chosen
// signal. A document with only one of the two has no switch.
export function DocumentViews({
  paragraphs,
  notes,
}: {
  paragraphs: Paragraph[];
  notes: DocumentNote[];
}) {
  const areaRef = useRef<HTMLDivElement>(null);
  const params = useSearchParams();
  const chosen = Number(params.get("signal"));
  const both = notes.length > 0 && paragraphs.length > 0;
  const view: View =
    paragraphs.length && (!notes.length || params.get("view") === "text")
      ? "text"
      : "list";

  // The other view has the same signal elsewhere on the page.
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (id) document.getElementById(id)?.scrollIntoView();
  }, [view]);

  const open = (next: View, signal: number | null, place: string) => {
    const query = new URLSearchParams();
    if (next === "text") query.set("view", next);
    if (signal) query.set("signal", String(signal));
    // Back returns to the same signal.
    if (place) window.history.replaceState(null, "", place);
    window.history.pushState(null, "", `?${query}${place}`);
  };

  // Further down the page, the other view opens at the signal being read.
  const change = (next: View) => {
    const area = areaRef.current;
    const scrolled = area && area.getBoundingClientRect().top < 0;
    const reading = scrolled
      ? [...area.querySelectorAll('[id^="signal-"]')].find(
          (row) => row.getBoundingClientRect().bottom > 120,
        )
      : null;
    open(next, chosen, reading ? `#${reading.id}` : "");
  };

  return (
    <div ref={areaRef} className="border-t border-ink">
      {both ? (
        <div className="wrap sticky top-0 z-10 border-b border-line bg-white py-2.5">
          <div role="group" aria-label="How to read it" className="flex">
            {(
              [
                ["list", "Signals and tags"],
                ["text", "In the text"],
              ] as const
            ).map(([name, label]) => (
              <button
                key={name}
                type="button"
                aria-pressed={view === name}
                onClick={() => (view === name ? null : change(name))}
                className={`min-h-10 border border-ink px-4 text-[0.9375rem] font-semibold first:rounded-l last:-ml-px last:rounded-r ${
                  view === name ? "bg-ink text-white" : "hover:bg-paper"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      ) : null}
      {view === "text" ? (
        <AnnotatedDocument paragraphs={paragraphs} notes={notes} />
      ) : (
        <div className="wrap [&_li:first-child]:border-t-0">
          <SignalList
            notes={notes}
            chosen={chosen}
            onShow={
              both ? (id) => open("text", id, `#signal-${id}`) : undefined
            }
          />
        </div>
      )}
    </div>
  );
}
