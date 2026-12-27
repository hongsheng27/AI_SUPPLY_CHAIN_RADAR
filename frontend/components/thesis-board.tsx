"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMemo, useState } from "react";

import { EvidenceGap } from "@/components/evidence-gap";
import {
  EvidenceTimeline,
  TimelineKey,
  WeekBars,
} from "@/components/evidence-timeline";
import { plural, signalHref } from "@/components/workspace-ui";
import {
  countByWeek,
  countLatest,
  countSides,
  drawnMarks,
  firstToRead,
  judgmentQuery,
  STATE_LABEL,
  WEIGHT_LABEL,
  type JudgedAssumption,
  type Judgment,
  type WeekCount,
} from "@/lib/judgments";
import { formatDate, type Timeline } from "@/lib/timeline";

const SIDE = {
  for: { word: "For", text: "text-for", border: "border-for" },
  against: { word: "Against", text: "text-against", border: "border-against" },
  neither: { word: "Neither", text: "text-muted", border: "border-line" },
};

const DISTANCE = {
  direct: "On this step of the chain",
  one_hop: "One step away in the chain",
  multi_hop: "Several steps away in the chain",
  unclear: null,
};

function SideCounts({
  count,
}: {
  count: { for: number; against: number; neither: number };
}) {
  return (
    <>
      <b className="text-for">{count.for} for</b>,{" "}
      <b className="text-against">{count.against} against</b>, {count.neither}{" "}
      neither
    </>
  );
}

function AssumptionTab({
  assumption,
  weeks,
  tallest,
  active,
  onOpen,
}: {
  assumption: JudgedAssumption;
  weeks: WeekCount[];
  // The fullest week of all assumptions, so that they share a scale.
  tallest: number;
  active: boolean;
  onOpen: () => void;
}) {
  const judged = assumption.judgments.length > 0;

  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onOpen}
      className={`flex flex-col gap-2 border-t-4 pb-3 pt-3.5 text-left hover:bg-paper ${
        active ? "border-ink" : "border-line"
      }`}
    >
      <span
        className={`flex-1 text-[1.0625rem] leading-tight ${
          active ? "font-extrabold" : "font-medium"
        }`}
      >
        {assumption.text}
      </span>
      {judged && weeks.length ? (
        <WeekBars weeks={weeks} tallest={tallest} />
      ) : null}
      <span className="flex w-full flex-wrap justify-between gap-x-3 text-[0.9375rem] text-muted">
        {judged ? (
          <>
            <span>
              <SideCounts count={countSides(assumption.judgments)} />
            </span>
            <span>{STATE_LABEL[assumption.state]}</span>
          </>
        ) : (
          (assumption.gap ? STATE_LABEL[assumption.state] : "Not judged yet")
        )}
      </span>
    </button>
  );
}

function SourceLink({ judgment }: { judgment: Judgment }) {
  const { document, signalId } = judgment;

  return (
    <Link
      href={signalHref(document.id, signalId)}
      className="link text-[0.9375rem] font-semibold"
    >
      {document.title}
      {document.published_at ? `, ${formatDate(document.published_at)}` : ""}
    </Link>
  );
}

// The chosen block in words: the source's sentence where it stands in the
// document, and why the model placed it on this side.
function ChosenSignal({
  judgment,
  place,
  onStep,
}: {
  judgment: Judgment;
  place: { index: number; total: number };
  onStep: (by: number) => void;
}) {
  const side = SIDE[judgment.side];
  const distance = DISTANCE[judgment.distance];
  const { context, quote } = judgment;
  const reason = judgment.reason ?? "The model gave no reason.";

  return (
    <section
      aria-label="The chosen signal"
      className="wrap grid gap-x-12 gap-y-6 pb-9 pt-6 md:grid-cols-[11rem_minmax(0,1fr)] lg:grid-cols-[11rem_minmax(0,1.25fr)_minmax(0,1fr)]"
    >
      <div className="flex flex-col gap-1 text-[0.9375rem]">
        <h2
          className={`text-3xl font-extrabold leading-tight tracking-[-0.02em] ${side.text}`}
        >
          {side.word}
        </h2>
        <p>{WEIGHT_LABEL[judgment.weight]}</p>
        <div className="text-muted">
          {judgment.node ? (
            <p>
              <Link href={`/nodes/${judgment.node.id}`} className="link">
                {judgment.node.name}
              </Link>
            </p>
          ) : null}
          {distance ? <p>{distance}</p> : null}
          {judgment.byAgent ? <p>Found by the agent</p> : null}
        </div>
      </div>

      <div className="lg:min-h-44">
        <p className="whitespace-pre-line font-serif text-[1.3125rem] leading-[1.6] text-pretty">
          {quote === null ? (
            <span className="text-muted">No quote was kept for this signal.</span>
          ) : context ? (
            <>
              <span className="text-[#6b727b]">{context.before}</span>{" "}
              <mark>{quote}</mark>{" "}
              <span className="text-[#6b727b]">{context.after}</span>
            </>
          ) : (
            <>“{quote}”</>
          )}
        </p>
        <p className="mt-3">
          <SourceLink judgment={judgment} />
        </p>
      </div>

      <div className="flex flex-col gap-4 max-md:order-first md:max-lg:col-start-2">
        <div className="flex items-center gap-2">
          <button
            type="button"
            className="btn"
            disabled={place.index === 0}
            onClick={() => onStep(-1)}
          >
            Earlier
          </button>
          <button
            type="button"
            className="btn"
            disabled={place.index === place.total - 1}
            onClick={() => onStep(1)}
          >
            Later
          </button>
          <span className="ml-1.5 text-sm text-muted">
            {place.index + 1} of {place.total}
          </span>
        </div>
        <p
          className={`border-l-3 pl-4 text-[0.9375rem] max-md:hidden ${side.border}`}
        >
          {reason}
        </p>
      </div>
      <p className={`border-l-3 pl-4 md:hidden ${side.border}`}>{reason}</p>
    </section>
  );
}

const PREVIEW = 3;
const SHORT_REASON = 170;

// The model often gives a whole paragraph: two lines of it are enough in a list.
function Reason({ judgment }: { judgment: Judgment }) {
  const [open, setOpen] = useState(false);
  const { reason } = judgment;
  const long = reason !== null && reason.length > SHORT_REASON;

  return (
    <div className="text-[0.9375rem] text-muted">
      <p className={long && !open ? "line-clamp-2" : ""}>
        <b className={SIDE[judgment.side].text}>
          {WEIGHT_LABEL[judgment.weight]}.
        </b>{" "}
        {judgment.byAgent ? "Found by the agent. " : null}
        {reason}
      </p>
      {long ? (
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
          className="link"
        >
          {open ? "Less" : "The whole reason"}
        </button>
      ) : null}
    </div>
  );
}

function JudgmentList({
  side,
  judgments,
}: {
  side: Judgment["side"];
  judgments: Judgment[];
}) {
  const [open, setOpen] = useState(false);
  const { word, text } = SIDE[side];
  const shown = open ? judgments : judgments.slice(0, PREVIEW);
  const rest = judgments.length - PREVIEW;

  return (
    <div>
      <h2 className={`heading ${text}`}>
        {judgments.length} {word.toLowerCase()}
      </h2>
      <ul className="mt-3">
        {shown.map((judgment) => (
          <li
            key={judgment.id}
            className="flex flex-col items-start gap-2 border-t border-line py-5"
          >
            {judgment.quote ? (
              <blockquote className="font-serif text-xl leading-[1.45]">
                “{judgment.quote}”
              </blockquote>
            ) : (
              <p className="text-lg">{judgment.summary}</p>
            )}
            <SourceLink judgment={judgment} />
            <Reason judgment={judgment} />
          </li>
        ))}
      </ul>
      {rest > 0 ? (
        <button
          type="button"
          className="btn"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? "Show fewer" : `Show ${rest} more`}
        </button>
      ) : null}
    </div>
  );
}

function OpenAssumption({
  assumption,
  timeline,
  signalId,
  onChoose,
}: {
  assumption: JudgedAssumption;
  timeline: Timeline | null;
  signalId: number | null;
  onChoose: (signalId: number) => void;
}) {
  const [previewed, setPreviewed] = useState<number | null>(null);
  const marks = useMemo(
    () => drawnMarks(assumption, timeline),
    [assumption, timeline],
  );
  const byId = useMemo(
    () => new Map(assumption.judgments.map((judgment) => [judgment.id, judgment])),
    [assumption],
  );
  const drawn = marks.flatMap(({ id }) => byId.get(id) ?? []);
  // The newest signal against the assumption, unless the address names one.
  const chosen =
    drawn.find((judgment) => judgment.signalId === signalId) ??
    drawn.findLast(({ side }) => side === "against") ??
    drawn.at(-1);
  const shown = drawn.find(({ id }) => id === previewed) ?? chosen;
  const sided = (side: Judgment["side"]) =>
    assumption.judgments.filter((judgment) => judgment.side === side);
  const [against, inFavour, neither] = [
    sided("against"),
    sided("for"),
    sided("neither"),
  ];
  const notDrawn = against.length + inFavour.length - drawn.length;

  function choose(judgment: Judgment | undefined) {
    if (!judgment) return;
    setPreviewed(null);
    onChoose(judgment.signalId);
  }

  if (!assumption.judgments.length) {
    return (
      <>
        <section className="sheet wrap mb-4 border-y border-ink py-12">
          <h2 className="heading">
            {assumption.gap
              ? "No signal in the documents speaks to this yet"
              : "Not judged yet"}
          </h2>
          <p className="mt-2 max-w-xl text-muted">
            {assumption.gap
              ? "Missing evidence is not evidence against it."
              : "“Judge new signals” reads what the documents say about this assumption and places each signal for or against it."}
          </p>
        </section>
        {assumption.gap ? (
          <EvidenceGap gap={assumption.gap} state={assumption.state} />
        ) : null}
      </>
    );
  }

  return (
    <>
      {timeline && shown ? (
        <>
          <EvidenceTimeline
            marks={marks}
            timeline={timeline}
            latest={countLatest(assumption, timeline)}
            chosen={shown.id}
            onPreview={setPreviewed}
            onChoose={(id) => choose(byId.get(id))}
          />
          <ChosenSignal
            judgment={shown}
            place={{ index: drawn.indexOf(shown), total: drawn.length }}
            onStep={(by) => choose(drawn[drawn.indexOf(shown) + by])}
          />
        </>
      ) : null}

      {assumption.gap ? (
        <EvidenceGap gap={assumption.gap} state={assumption.state} />
      ) : null}

      <div className="wrap">
        {against.length || inFavour.length ? (
          <section
            aria-label="All signals for and against"
            className="grid gap-x-14 gap-y-9 border-t border-ink pb-8 pt-7 md:grid-cols-2"
          >
            <JudgmentList side="against" judgments={against} />
            <JudgmentList side="for" judgments={inFavour} />
          </section>
        ) : null}

        {neither.length ? (
          <details className="group border-t border-line py-4">
            <summary className="flex min-h-11 items-center font-semibold">
              <span className="link">
                {plural(neither.length, "signal")} that{" "}
                {neither.length === 1 ? "speaks" : "speak"} neither for nor
                against
              </span>
            </summary>
            <div className="max-w-3xl pt-4">
              <JudgmentList side="neither" judgments={neither} />
            </div>
          </details>
        ) : null}

        <div className="border-t border-line pt-5 text-sm text-muted">
          <TimelineKey className="mb-2 flex md:hidden" />
          <p>
            A model placed these signals, so treat each one as a lead to check.
            {notDrawn
              ? ` ${plural(notDrawn, "signal")} from documents without a date ${notDrawn === 1 ? "is" : "are"} listed but not drawn.`
              : ""}
            {assumption.replaced
              ? ` ${plural(assumption.replaced, "judgment")} of signals that a later extraction replaced ${assumption.replaced === 1 ? "is" : "are"} left out.`
              : ""}
          </p>
        </div>
      </div>
    </>
  );
}

// A confirmed thesis: its assumptions side by side, and the open one drawn week
// by week. The open assumption and the chosen signal are kept in the address,
// so a link can point at them and the browser's Back button returns to them.
export function ThesisBoard({
  assumptions,
  timeline,
}: {
  assumptions: JudgedAssumption[];
  timeline: Timeline | null;
}) {
  const params = useSearchParams();
  const wanted = Number(params.get("assumption"));
  const signal = params.get("signal");
  const open =
    assumptions.find(({ id }) => id === wanted) ??
    firstToRead(assumptions, timeline);
  const weeks = assumptions.map((assumption) =>
    countByWeek(drawnMarks(assumption, timeline), timeline?.bins.length ?? 0),
  );
  const tallest = Math.max(1, ...weeks.flat().flatMap(Object.values<number>));

  return (
    <>
      <div className="wrap">
        <div
          role="group"
          aria-label="What has to be true"
          className="grid gap-x-7 md:grid-cols-[repeat(auto-fit,minmax(15rem,1fr))]"
        >
          {assumptions.map((assumption, index) => (
            <AssumptionTab
              key={assumption.id}
              assumption={assumption}
              weeks={weeks[index]}
              tallest={tallest}
              active={assumption === open}
              onOpen={() =>
                window.history.replaceState(null, "", judgmentQuery(assumption.id))
              }
            />
          ))}
        </div>
      </div>
      <OpenAssumption
        key={open.id}
        assumption={open}
        timeline={timeline}
        signalId={signal === null ? null : Number(signal)}
        onChoose={(signalId) =>
          window.history.replaceState(null, "", judgmentQuery(open.id, signalId))
        }
      />
    </>
  );
}
