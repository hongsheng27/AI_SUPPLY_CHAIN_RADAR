"use client";

import type { CSSProperties, MouseEvent, PointerEvent } from "react";

import { plural } from "@/components/workspace-ui";
import type { ImpactWeight } from "@/lib/api/workspace-contract";
import type { DrawnMark, WeekCount } from "@/lib/judgments";
import type { Timeline } from "@/lib/timeline";

// Heights in pixels. They are fixed, so the figure is as tall before the
// browser has laid it out as after.
const MONTHS = 46;
const WEEK = 24;
const PAGES = 18;
const ABOVE = 226;
const COUNT = 24;
const LEGEND = 38;
// The note on the newest documents, above their weeks.
const NOTE = 62;
const TALLEST_BLOCK = 15;

const BLOCK: Record<DrawnMark["side"], Record<ImpactWeight, string>> = {
  for: {
    high: "border-for bg-for",
    medium: "border-for bg-for/45",
    low: "border-for bg-white",
    unknown: "border-for bg-white",
  },
  against: {
    high: "border-against bg-against",
    medium: "border-against bg-against/45",
    low: "border-against bg-white",
    unknown: "border-against bg-white",
  },
};

const HEAVIEST_FIRST: ImpactWeight[] = ["high", "medium", "low", "unknown"];

// How to read the figure. It stands inside the figure on a wide screen and
// under the lists on a narrow one.
export function TimelineKey({ className }: { className: string }) {
  return (
    <p className={`flex-wrap items-center gap-x-3 gap-y-1 text-sm ${className}`}>
      <span>One block is one signal.</span>
      {(["high", "medium", "low"] as const).map((weight) => (
        <span key={weight} className="inline-flex items-center gap-1.5">
          <span
            aria-hidden
            className={`h-3 w-5 border-[1.5px] ${BLOCK.for[weight]}`}
          />
          {weight} weight
        </span>
      ))}
    </p>
  );
}

function PageIcon() {
  return (
    <svg viewBox="0 0 11 14" className="block w-(--page)">
      <path
        d="M.6.6H7L10.4 4V13.4H.6ZM7 .6V4H10.4"
        fill="#fff"
        stroke="currentColor"
        strokeWidth="1.2"
      />
    </svg>
  );
}

function Stack({
  marks,
  side,
  row,
  chosen,
  week,
}: {
  marks: DrawnMark[];
  side: DrawnMark["side"];
  row: number;
  chosen: number;
  week: number;
}) {
  return (
    <div
      className={`flex w-full items-center motion-safe:animate-[settle_320ms_ease-out_both] ${
        side === "for" ? "flex-col-reverse" : "flex-col"
      }`}
      style={{ animationDelay: `${week * 30}ms` }}
    >
      {marks.map(({ id, weight }) => (
        <span
          key={id}
          data-judgment={id}
          className="group flex w-(--block) py-px"
          style={{ height: row }}
        >
          <span
            className={`flex-1 border-[1.5px] ${BLOCK[side][weight]} ${
              id === chosen
                ? "outline-2 outline-offset-1 outline-ink"
                : "group-hover:outline-2 group-hover:outline-muted"
            }`}
          />
        </span>
      ))}
      {marks.length ? (
        <b
          className={`text-sm leading-6 ${
            side === "for" ? "text-for" : "text-against"
          }`}
        >
          {marks.length}
        </b>
      ) : null}
    </div>
  );
}

// The judged signals of one assumption by the week their document came out:
// those for it stacked above the line, those against it below. A thin line
// leads from the chosen one down to its sentence.
export function EvidenceTimeline({
  marks,
  timeline,
  latest,
  chosen,
  onPreview,
  onChoose,
}: {
  marks: DrawnMark[];
  timeline: Timeline;
  latest: { for: number; against: number };
  chosen: number;
  onPreview: (id: number | null) => void;
  onChoose: (id: number) => void;
}) {
  const { bins, groups, latest: newest } = timeline;
  const columns: CSSProperties = {
    gridTemplateColumns: `repeat(${bins.length}, minmax(0, 1fr))`,
  };
  const weeks = bins.map((bin, week) => {
    const stack = (side: DrawnMark["side"]) =>
      marks
        .filter((mark) => mark.bin === week && mark.side === side)
        .sort(
          (a, b) =>
            HEAVIEST_FIRST.indexOf(a.weight) - HEAVIEST_FIRST.indexOf(b.weight),
        );
    return { ...bin, for: stack("for"), against: stack("against") };
  });

  // Every block is as tall as the fullest week allows.
  const room = (week: number) =>
    ABOVE - COUNT - (newest && week >= newest.from ? NOTE : 0);
  const row = Math.max(
    2,
    Math.floor(
      Math.min(
        TALLEST_BLOCK,
        ...weeks.map((week, index) => room(index) / week.for.length),
        ...weeks.map((week) => ABOVE / week.against.length),
      ),
    ),
  );
  const pages =
    Math.ceil(Math.max(...bins.map(({ documents }) => documents)) / 5) * PAGES;
  const below =
    Math.max(1, ...weeks.map(({ against }) => against.length)) * row +
    COUNT +
    LEGEND;
  const axis = WEEK + pages + ABOVE;

  const chosenWeek = marks.find(({ id }) => id === chosen)?.bin ?? 0;
  // Where the line to the sentence starts, measured from the top of the week.
  const place = (["for", "against"] as const).map((side) =>
    weeks[chosenWeek][side].findIndex(({ id }) => id === chosen),
  );
  const start =
    place[0] >= 0 ? axis - (place[0] + 0.5) * row : axis + 2 + (place[1] + 0.5) * row;

  const under = (event: MouseEvent | PointerEvent) => {
    const block = (event.target as Element).closest<HTMLElement>(
      "[data-judgment]",
    );
    return block ? Number(block.dataset.judgment) : null;
  };
  const latestText = `${latest.for} for, ${latest.against} against`;

  return (
    <div className="wrap border-y border-ink">
      <div
        className="relative [container-type:inline-size]"
        style={
          {
            "--page": `min(11px, calc(100cqw / ${bins.length * 6.6}))`,
            "--block": "min(46px, 66%)",
          } as CSSProperties
        }
      >
        <div aria-hidden className="absolute inset-0 grid" style={columns}>
          {newest ? (
            <div
              className="row-start-1 bg-paper"
              style={{
                gridColumn: `${newest.from + 1} / -1`,
                marginTop: MONTHS - 4,
              }}
            />
          ) : null}
          {groups.map(({ start: first, size }, index) => (
            <div
              key={first}
              className={`row-start-1 ${index ? "border-l border-[#aeb4bb]" : ""}`}
              // Ends above the key.
              style={{
                gridColumn: `${first + 1} / span ${size}`,
                marginBottom: LEGEND,
              }}
            />
          ))}
        </div>

        <div
          aria-hidden
          className="relative grid items-start pt-3 text-[clamp(1.125rem,2vw,1.5rem)] font-extrabold leading-none tracking-[-0.02em]"
          style={{ ...columns, height: MONTHS }}
        >
          {groups.map(({ label, start: first, size }, index) => (
            <span
              key={first}
              // A month with a single week has no room for its name beside the
              // next one on a narrow screen.
              className={`whitespace-nowrap ${index ? "pl-3" : ""} ${size < 2 ? "max-md:invisible" : ""}`}
              style={{ gridColumn: `${first + 1} / span ${size}` }}
            >
              {label}
            </span>
          ))}
        </div>

        <div
          role="img"
          aria-label={`${plural(marks.length, "signal")} by week, those for the assumption above the line and those against it below.${
            newest ? ` The latest three documents have ${latestText}.` : ""
          }`}
          onPointerMove={(event) => {
            if (event.pointerType === "mouse") onPreview(under(event));
          }}
          onPointerLeave={() => onPreview(null)}
          onClick={(event) => {
            const id = under(event);
            if (id !== null) onChoose(id);
          }}
          className="relative grid"
          style={columns}
        >
          {weeks.map((week, index) => (
            <div key={index} className="relative">
              <p
                className={`text-center text-[0.8125rem] font-semibold md:text-[0.9375rem] ${
                  week.documents ? "" : "text-muted"
                } ${bins.length > 14 && index % 2 ? "max-md:invisible" : ""}`}
                style={{ height: WEEK }}
              >
                {week.label}
              </p>
              <div
                className="mx-auto flex flex-wrap content-start justify-center gap-x-[calc(var(--page)*0.3)] gap-y-1"
                style={{ height: pages, maxWidth: "calc(var(--page) * 6.5)" }}
              >
                {Array.from({ length: week.documents }, (_, page) => (
                  <PageIcon key={page} />
                ))}
              </div>
              <div className="flex items-end" style={{ height: ABOVE }}>
                <Stack
                  marks={week.for}
                  side="for"
                  row={row}
                  chosen={chosen}
                  week={index}
                />
              </div>
              <div className="h-0.5 bg-ink" />
              <div style={{ height: below }}>
                <Stack
                  marks={week.against}
                  side="against"
                  row={row}
                  chosen={chosen}
                  week={index}
                />
              </div>
              {index === chosenWeek ? (
                <div
                  className="pointer-events-none absolute bottom-0 border-r-[1.5px] border-t-[1.5px] border-ink"
                  style={{
                    top: start,
                    left: "calc(50% + min(23px, 33%) + 3px)",
                    width: "min(9px, 12%)",
                  }}
                >
                  <span className="absolute -right-[7px] top-full border-x-[6px] border-t-[7px] border-x-transparent border-t-ink" />
                </div>
              ) : null}
            </div>
          ))}
        </div>

        {newest ? (
          <p
            className="pointer-events-none absolute right-0 text-center leading-tight max-md:w-auto! max-md:whitespace-nowrap max-md:pr-1.5 max-md:text-right"
            style={{
              top: MONTHS + WEEK + pages + 8,
              width: `${((bins.length - newest.from) / bins.length) * 100}%`,
            }}
          >
            <span className="text-sm">
              Latest three<span className="max-md:hidden"> documents</span>
            </span>
            <br />
            <b className="text-[clamp(1.0625rem,1.7vw,1.375rem)] font-extrabold tracking-[-0.01em]">
              {latestText}
            </b>
          </p>
        ) : null}
        <TimelineKey
          // Out of the way of the line that runs down from the chosen signal.
          className={`pointer-events-none absolute bottom-2.5 hidden md:flex ${
            chosenWeek < bins.length / 2 ? "right-0" : "left-0"
          }`}
        />
      </div>
    </div>
  );
}

// The same weeks, small enough to compare the assumptions side by side.
// `tallest` is the fullest week of all of them, so that they share a scale.
export function WeekBars({
  weeks,
  tallest,
}: {
  weeks: WeekCount[];
  tallest: number;
}) {
  const height = (count: number) => count && Math.max(2, (count / tallest) * 34);

  return (
    <svg
      aria-hidden
      viewBox={`0 0 ${weeks.length * 10} 48`}
      preserveAspectRatio="none"
      className="block h-12 w-full"
    >
      {weeks.map((week, index) => (
        <g key={index}>
          <rect
            x={index * 10 + 2}
            y={35 - height(week.for)}
            width="6"
            height={height(week.for)}
            className="fill-for"
          />
          <rect
            x={index * 10 + 2}
            y="37"
            width="6"
            height={Math.min(11, height(week.against))}
            className="fill-against"
          />
        </g>
      ))}
      <rect y="35" width={weeks.length * 10} height="2" className="fill-ink" />
    </svg>
  );
}
