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

const CARD = { width: 232, height: 76 };
const ROW = 108;
const EDGE = 16;

export type SheetCompany = { id: number; name: string; signals: number };

function StepCard({
  step,
  active,
  onChoose,
  className = "",
  style,
}: {
  step: Step;
  active: boolean;
  onChoose: (id: number) => void;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={() => onChoose(step.id)}
      className={`rounded border border-ink px-3 py-2 text-left leading-tight ${
        active ? "bg-ink text-white" : "bg-white hover:bg-[#e3eaf1]"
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

// The line between two linked steps, which turns halfway where their rows
// differ. The arrow points at the customer; a broken line has none.
function Connector({
  from,
  to,
  columns,
  directed,
  active,
}: {
  from: StepPlace;
  to: StepPlace;
  columns: number;
  directed: boolean;
  active: boolean;
}) {
  const [left, right] = from.column <= to.column ? [from, to] : [to, from];
  const share = (place: StepPlace) => place.column / Math.max(1, columns - 1);
  const [start, end] = [middleOf(left), middleOf(right)];
  const top = Math.min(start, end);

  return (
    <div
      aria-hidden
      className={`pointer-events-none absolute ${active ? "text-ink" : "text-[#8d959e]"}`}
      style={{
        top,
        height: Math.abs(start - end),
        left: `calc(${EDGE + CARD.width}px + ${acrossSheet(share(left))})`,
        width: `calc(${acrossSheet(share(right) - share(left))} - ${CARD.width}px)`,
      }}
    >
      <svg
        viewBox={`0 0 100 ${Math.max(1, Math.abs(start - end))}`}
        preserveAspectRatio="none"
        className="absolute left-0 top-0 h-full min-h-px overflow-visible"
        style={{ width: directed ? "calc(100% - 9px)" : "100%" }}
      >
        <path
          d={`M0 ${start - top}H50V${end - top}H100`}
          fill="none"
          stroke="currentColor"
          strokeWidth={active ? 2.5 : 1.5}
          strokeDasharray={directed ? undefined : "5 5"}
          vectorEffect="non-scaling-stroke"
        />
      </svg>
      {directed ? (
        <span
          className="absolute right-0 -mt-1.5 border-y-[6px] border-l-[10px] border-y-transparent border-l-current"
          style={{ top: end - top }}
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

  return (
    <>
      <section aria-label="The supply chain" className="sheet border-y border-ink">
        <div className="wrap overflow-x-auto py-3">
          <div className="relative -mx-4 min-w-[54rem]" style={{ height }}>
            {[false, true].flatMap((active) =>
              // Those of the chosen step last, on top of the others.
              links
                .filter(
                  ({ from, to }) => [from, to].includes(chosenId) === active,
                )
                .map((link) => (
                  <Connector
                    key={`${link.from}-${link.to}`}
                    from={places.get(link.from)!}
                    to={places.get(link.to)!}
                    columns={columns}
                    directed={link.directed}
                    active={active}
                  />
                )),
            )}
            {steps.map((step) => {
              const place = places.get(step.id);
              if (!place) return null;
              const share = columns > 1 ? place.column / (columns - 1) : 0;
              return (
                <StepCard
                  key={step.id}
                  step={step}
                  active={step.id === chosenId}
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
