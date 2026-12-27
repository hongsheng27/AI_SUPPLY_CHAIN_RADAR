"use client";

import { type RefObject, useEffect, useState } from "react";

// From the middle of a row of text to the space under it.
const UNDER = 15;

// A thin line from a place in the text to its entry in the other column. It
// leaves the text through the space under its row, turns once it is past
// `rail`, the right edge of the text, and ends at the entry's number. On a
// narrow screen the two stand above each other and there is no line.
export function LinkLine({
  areaRef,
  from,
  to,
  rail,
  past,
}: {
  // The positioned element that holds everything the line touches.
  areaRef: RefObject<HTMLElement | null>;
  // Selectors, looked up inside the area.
  from: string;
  to: string;
  rail: string;
  // How far past the rail the line turns; negative is before it.
  past: number;
}) {
  const ends = `${from} ${to}`;
  const [line, setLine] = useState<{ ends: string; path: string } | null>(null);

  useEffect(() => {
    const area = areaRef.current;
    if (!area) return;

    // Text that wraps differently moves both ends. Also runs once at the start.
    const observer = new ResizeObserver(() => {
      const base = area.getBoundingClientRect();
      // The last row of a quote that runs over several.
      const start = [...area.querySelectorAll(from)]
        .at(-1)
        ?.getClientRects();
      const end = area.querySelector(to)?.getBoundingClientRect();
      const edge = area.querySelector(rail)?.getBoundingClientRect();
      const row = start?.[start.length - 1];
      if (!row || !end || !edge || end.left < edge.right - 10) {
        setLine(null);
        return;
      }

      const x = Math.max(row.right - 13, row.left) - base.left;
      const y = row.top + row.height / 2 - base.top;
      const turn = edge.right + past - base.left;
      const target = end.top + end.height / 2 - base.top;
      setLine({
        ends: `${from} ${to}`,
        path: `M${x} ${y + 11}V${y + UNDER}H${turn}V${target}H${end.left - base.left}`,
      });
    });
    observer.observe(area);
    return () => observer.disconnect();
  }, [areaRef, from, to, rail, past]);

  if (line?.ends !== ends) return null;

  return (
    <svg
      key={ends}
      aria-hidden
      className="pointer-events-none absolute inset-0 size-full"
    >
      <path
        d={line.path}
        pathLength="1"
        strokeDasharray="1"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        className="motion-safe:animate-[trace_380ms_ease-out]"
      />
    </svg>
  );
}
