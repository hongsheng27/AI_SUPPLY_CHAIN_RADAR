"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import type { CSSProperties } from "react";

import { plural } from "@/components/workspace-ui";
import {
  layoutSteps,
  type Step,
  type StepLink,
  type StepPlace,
} from "@/lib/supply-chain";

const CARD = { width: 148, height: 112 };
const ROW = 132;
const EDGE = 16;
// The least room between two columns. A narrower window scrolls sideways.
const GAP = 40;

export type SheetCompany = { id: number; name: string; signals: number };

function StepCard({
  step,
  active,
  faded = false,
  onChoose,
  className = "",
  style,
}: {
  step: Step;
  active: boolean;
  // Not linked to the chosen step.
  faded?: boolean;
  onChoose: (id: number) => void;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={() => onChoose(step.id)}
      className={`rounded border px-3 py-2 text-left leading-tight ${
        active
          ? "border-ink bg-ink text-white"
          : faded
            ? "border-[#b9c2cb] bg-white text-muted hover:bg-[#e3eaf1]"
            : "border-ink bg-white hover:bg-[#e3eaf1]"
      } ${className}`}
      style={style}
    >
      <span className="block text-[0.9375rem] font-semibold">{step.name}</span>
      <span
        className={`text-[0.8125rem] ${active ? "text-white/80" : "text-muted"}`}
      >
        {plural(step.signals, "signal")}
      </span>
    </button>
  );
}

function StepLinks({
  title,
  links,
  other,
  onChoose,
}: {
  title: string;
  links: StepLink[];
  // The step at the far end of a link.
  other: (link: StepLink) => Step;
  onChoose: (id: number) => void;
}) {
  if (!links.length) return null;

  return (
    <div>
      <h3 className="font-bold">{title}</h3>
      <ul className="mt-1.5 space-y-3">
        {links.map((link) => (
          <li key={`${link.from}-${link.to}`}>
            <button
              type="button"
              onClick={() => onChoose(other(link).id)}
              className="link text-left text-lg font-semibold leading-snug"
            >
              {other(link).name}
            </button>
            <p className="text-[0.9375rem] text-muted">
              {link.documentId ? (
                <Link href={`/sources/${link.documentId}`} className="link">
                  Stated in a document
                </Link>
              ) : (
                "Entered by hand, no document behind it"
              )}
            </p>
          </li>
        ))}
      </ul>
    </div>
  );
}

// A part of the way from the first column to the last.
const acrossSheet = (share: number) =>
  `(100% - ${CARD.width + EDGE * 2}px) * ${share}`;
const middleOf = ({ row }: StepPlace) => EDGE + row * ROW + ROW / 2;

// A turn of a line: so far across the sheet, a few pixels from there, and down.
type Turn = { share: number; px: number; y: number };

// The line between two linked steps. It turns only between columns and crosses
// other columns only between rows, so it never runs behind a card. The arrow
// points at the customer; a broken line has none.
function Connector({
  from,
  to,
  columns,
  directed,
}: {
  from: StepPlace;
  to: StepPlace;
  columns: number;
  directed: boolean;
}) {
  const [left, right] = from.column <= to.column ? [from, to] : [to, from];
  const share = (place: StepPlace) => place.column / Math.max(1, columns - 1);
  const [start, end] = [middleOf(left), middleOf(right)];
  // Two related steps can share a column: their line leaves and returns on the
  // right. A customer always stands to the right of its supplier.
  const sameColumn = left.column === right.column;
  const edge = { share: share(left), px: EDGE + CARD.width };
  const lane = { ...edge, px: edge.px + GAP / 2 };
  const goal = {
    share: share(right),
    px: EDGE + (sameColumn ? CARD.width : 0),
  };
  const lastLane = { ...goal, px: goal.px - GAP / 2 };
  const between = EDGE + (right.row + (right.row < left.row ? 1 : 0)) * ROW;

  const turns: Turn[] =
    right.column - left.column > 1
      ? [
          { ...edge, y: start },
          { ...lane, y: start },
          { ...lane, y: between },
          { ...lastLane, y: between },
          { ...lastLane, y: end },
          { ...goal, y: end },
        ]
      : [
          { ...edge, y: start },
          { ...lane, y: start },
          { ...lane, y: end },
          { ...goal, y: end },
        ];

  return (
    <div aria-hidden className="pointer-events-none text-ink">
      {turns.slice(1).map((turn, index) => {
        const before = turns[index];
        // The way back to a step in the same column runs to the left.
        const [a, b] =
          sameColumn && turn.px < before.px ? [turn, before] : [before, turn];
        const flat = a.y === b.y;
        return (
          <span
            key={index}
            className={`absolute border-current ${directed ? "border-solid" : "border-dashed"}`}
            style={{
              left: `calc(${a.px - 1}px + ${acrossSheet(a.share)})`,
              top: Math.min(a.y, b.y) - 1,
              ...(flat
                ? {
                    borderTopWidth: 2,
                    width: `calc(${b.px - a.px + 2}px + ${acrossSheet(b.share - a.share)})`,
                  }
                : { borderLeftWidth: 2, height: Math.abs(a.y - b.y) + 2 }),
            }}
          />
        );
      })}
      {directed ? (
        <span
          className="absolute -ml-2.5 -mt-1.5 border-y-[6px] border-l-[10px] border-y-transparent border-l-current"
          style={{
            left: `calc(${goal.px}px + ${acrossSheet(goal.share)})`,
            top: end,
          }}
        />
      ) : null}
    </div>
  );
}

// The supply chain drawn flat, suppliers on the left. The chosen step is kept
// in the address, like the chosen signal on the other pages.
export function SupplySheet({
  steps,
  links,
  companies,
}: {
  steps: Step[];
  links: StepLink[];
  // The companies of each step.
  companies: Record<number, SheetCompany[]>;
}) {
  const params = useSearchParams();
  const { places, columns, rows } = layoutSteps(steps, links);
  const stepById = new Map(steps.map((step) => [step.id, step]));
  const degree = (id: number) =>
    links.filter(({ from, to }) => from === id || to === id).length;
  const chosen =
    stepById.get(Number(params.get("step"))) ??
    [...steps].sort((a, b) => degree(b.id) - degree(a.id))[0];
  const chosenId = chosen.id;
  const unlinked = steps.filter(({ id }) => !places.has(id));
  const height = rows * ROW + EDGE * 2;

  const choose = (id: number) =>
    window.history.replaceState(null, "", `?step=${id}`);
  const suppliers = links.filter((link) => link.directed && link.to === chosenId);
  const customers = links.filter((link) => link.directed && link.from === chosenId);
  const related = links.filter(
    (link) => !link.directed && [link.from, link.to].includes(chosenId),
  );
  const here = companies[chosenId] ?? [];
  // All the lines at once cross each other too often to follow, so only those of
  // the chosen step are drawn.
  const drawn = [...suppliers, ...customers, ...related];
  const linkedToChosen = new Set(drawn.flatMap(({ from, to }) => [from, to]));

  return (
    <>
      <section aria-label="The supply chain" className="sheet border-y border-ink">
        <div className="wrap overflow-x-auto py-3">
          <div
            className="relative -mx-4"
            style={{ height, minWidth: columns * (CARD.width + GAP) }}
          >
            {drawn.map((link) => (
              <Connector
                key={`${link.from}-${link.to}`}
                from={places.get(link.from)!}
                to={places.get(link.to)!}
                columns={columns}
                directed={link.directed}
              />
            ))}
            {steps.map((step) => {
              const place = places.get(step.id);
              if (!place) return null;
              const share = columns > 1 ? place.column / (columns - 1) : 0;
              return (
                <StepCard
                  key={step.id}
                  step={step}
                  active={step.id === chosenId}
                  faded={!linkedToChosen.has(step.id)}
                  onChoose={choose}
                  className="absolute"
                  style={{
                    ...CARD,
                    left: `calc(${EDGE}px + ${acrossSheet(share)})`,
                    top: EDGE + place.row * ROW + (ROW - CARD.height) / 2,
                  }}
                />
              );
            })}
          </div>
        </div>
        {unlinked.length ? (
          <div className="wrap pb-6">
            <h2 className="text-[0.9375rem] font-bold">
              Not linked to another step yet
            </h2>
            <div className="mt-2.5 flex flex-wrap gap-2.5">
              {unlinked.map((step) => (
                <StepCard
                  key={step.id}
                  step={step}
                  active={step.id === chosenId}
                  onChoose={choose}
                  className="w-56 max-w-full border-dashed"
                />
              ))}
            </div>
          </div>
        ) : null}
      </section>

      <section
        aria-live="polite"
        className="wrap grid gap-x-16 gap-y-8 pb-10 pt-7 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.2fr)]"
      >
        <div>
          <h2 className="text-3xl font-extrabold leading-tight tracking-[-0.02em]">
            {chosen.name}
          </h2>
          <p className="mt-2">
            <Link href={`/nodes/${chosenId}`} className="link font-semibold">
              {chosen.signals
                ? `${plural(chosen.signals, "signal")} in the documents`
                : "Open this step"}
            </Link>
          </p>
        </div>
        <div className="space-y-6">
          <StepLinks
            title="Supplied by"
            links={suppliers}
            other={({ from }) => stepById.get(from)!}
            onChoose={choose}
          />
          <StepLinks
            title="Supplies"
            links={customers}
            other={({ to }) => stepById.get(to)!}
            onChoose={choose}
          />
          <StepLinks
            title="Related to"
            links={related}
            other={({ from, to }) =>
              stepById.get(from === chosenId ? to : from)!
            }
            onChoose={choose}
          />
          {suppliers.length + customers.length + related.length ? null : (
            <p className="text-muted">No link to another step is stored.</p>
          )}
        </div>
        <div>
          <h3 className="font-bold">
            {here.length
              ? `${here.length === 1 ? "1 company works" : `${here.length} companies work`} here`
              : "No company is placed here"}
          </h3>
          <ul className="mt-1.5 space-y-1.5">
            {here.map((company) => (
              <li key={company.id}>
                <Link href={`/companies/${company.id}`} className="link">
                  {company.name}
                </Link>
                <span className="text-muted">
                  , {plural(company.signals, "signal")}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </>
  );
}
