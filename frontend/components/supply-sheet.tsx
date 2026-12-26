"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useMemo } from "react";

import { PencilCanvas } from "@/components/pencil-canvas";
import { plural } from "@/components/workspace-ui";
import { drawPencil, pencilRing, type Point } from "@/lib/pencil";
import { layoutSteps, type Step, type StepLink } from "@/lib/supply-chain";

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
  style?: React.CSSProperties;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={() => onChoose(step.id)}
      className={`rounded border border-ink bg-white px-3 py-2 text-left leading-tight hover:bg-[#fff6cc] ${className}`}
      style={style}
    >
      <span
        className={`block text-[0.9375rem] ${active ? "font-extrabold" : "font-semibold"}`}
      >
        {step.name}
      </span>
      <span className="text-[0.8125rem] text-muted">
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
  const layout = useMemo(() => layoutSteps(steps, links), [steps, links]);
  const { places, columns, rows } = layout;
  const stepById = new Map(steps.map((step) => [step.id, step]));
  const degree = (id: number) =>
    links.filter(({ from, to }) => from === id || to === id).length;
  const chosen =
    stepById.get(Number(params.get("step"))) ??
    [...steps].sort((a, b) => degree(b.id) - degree(a.id))[0];
  const chosenId = chosen.id;
  const unlinked = steps.filter(({ id }) => !places.has(id));
  const height = rows * ROW + EDGE * 2;

  const draw = useCallback(
    (paper: CanvasRenderingContext2D, width: number) => {
      const spread = columns > 1 ? (width - CARD.width - EDGE * 2) / (columns - 1) : 0;
      const box = (id: number) => {
        const { column, row } = layout.places.get(id)!;
        const left = EDGE + column * spread;
        return { left, right: left + CARD.width, y: EDGE + row * ROW + ROW / 2 };
      };

      links.forEach(({ from, to, directed }, index) => {
        const [first, last] =
          box(from).left <= box(to).left ? [box(from), box(to)] : [box(to), box(from)];
        const active = from === chosenId || to === chosenId;
        const thick = active ? 3.6 : 2;
        // Clear of the pencil ring around the chosen step.
        const gap = (card: { left: number }) =>
          active && card.left === box(chosenId).left ? 20 : 6;
        const start: Point = [first.right + gap(first), first.y];
        const end: Point = [last.left - gap(last), last.y];
        const at = (share: number): Point => [
          start[0] + (end[0] - start[0]) * share,
          start[1] + (end[1] - start[1]) * share,
        ];

        if (directed) {
          // A slight bow, as a hand draws it.
          const [x, y] = at(0.5);
          drawPencil(paper, [start, [x, y - 2.5], end], thick, "ink", index + 11);
          const angle = Math.atan2(end[1] - start[1], end[0] - start[0]);
          const barb = (turn: number): Point => [
            end[0] - Math.cos(angle + turn) * 13,
            end[1] - Math.sin(angle + turn) * 13,
          ];
          drawPencil(paper, [barb(0.55), end, barb(-0.55)], thick, "ink", index + 41);
          return;
        }
        const dashes = Math.max(3, Math.round((end[0] - start[0]) / 15));
        for (let dash = 0; dash < dashes; dash += 1) {
          drawPencil(
            paper,
            [at((dash + 0.2) / dashes), at((dash + 0.6) / dashes)],
            thick,
            "ink",
            index * 40 + dash + 80,
          );
        }
      });

      if (layout.places.has(chosenId)) {
        const { left, y } = box(chosenId);
        drawPencil(
          paper,
          pencilRing(
            left + CARD.width / 2,
            y,
            CARD.width / 2 + 11,
            CARD.height / 2 + 11,
            chosenId,
            "card",
          ),
          2.6,
          "ink",
          chosenId + 7,
        );
      }
    },
    [layout, links, columns, chosenId],
  );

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
                    left: `calc(${EDGE}px + (100% - ${CARD.width + EDGE * 2}px) * ${share})`,
                    top: EDGE + place.row * ROW + (ROW - CARD.height) / 2,
                  }}
                />
              );
            })}
            {/* Over the cards, so that the ring goes around the chosen one. */}
            <PencilCanvas
              draw={draw}
              className="pointer-events-none absolute inset-0 size-full"
            />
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
                  className={`w-56 max-w-full border-dashed ${
                    step.id === chosenId ? "outline-3 outline-offset-2 outline-ink" : ""
                  }`}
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
