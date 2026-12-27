// Signals counted as ticks, in fives: one tick is one signal. All sizes are in
// ticks, and the drawing is stretched to the room it gets.

const TICK = 0.68;
const PAUSE = 0.7;
// A tick and the space after it, at full size.
const PIXELS = 8;
const AXIS = 1.1;

const placeOf = (index: number) => index + Math.floor(index / 5) * PAUSE;
const lengthOf = (count: number) => (count ? placeOf(count - 1) + TICK : 0);

function ticks(count: number, at: (place: number) => number) {
  return Array.from(
    { length: count },
    (_, index) => `M${at(placeOf(index)).toFixed(2)} 0h${TICK}v1h-${TICK}z`,
  ).join("");
}

// The signals of one row. `most` is the largest count in the list, so that its
// rows share a scale.
export function Ticks({ count, most }: { count: number; most: number }) {
  const total = lengthOf(most);

  return (
    <svg
      aria-hidden
      viewBox={`0 0 ${total} 1`}
      preserveAspectRatio="none"
      className="block h-5 w-full"
      style={{ maxWidth: total * PIXELS }}
    >
      <path d={ticks(count, (place) => place)} className="fill-ink" />
    </svg>
  );
}

export type MostSignals = { supports: number; weakens: number };

// The line between the two sides stands at the same place in every row of a
// list, and the rows share a scale: `most` is the largest count on each side.
function measure(most: MostSignals) {
  const middle = lengthOf(most.weakens) + AXIS;
  return { middle, total: middle + AXIS + lengthOf(most.supports) };
}

export function SideHeads({ most }: { most: MostSignals }) {
  const { middle, total } = measure(most);
  const share = (middle / total) * 100;

  return (
    <p aria-hidden className="px-8 text-[0.9375rem] font-bold max-sm:text-[0.8125rem]">
      <span className="relative block h-6" style={{ maxWidth: total * PIXELS }}>
        <span
          className="absolute whitespace-nowrap text-against"
          style={{ right: `calc(${100 - share}% + 7px)` }}
        >
          Against
        </span>
        <span
          className="absolute text-for"
          style={{ left: `calc(${share}% + 7px)` }}
        >
          For
        </span>
      </span>
    </p>
  );
}

// Against to the left of the line, for to the right of it.
export function SideTicks({
  supports,
  weakens,
  most,
}: MostSignals & { most: MostSignals }) {
  const { middle, total } = measure(most);
  const share = (ticksIn: number) => `${(ticksIn / total) * 100}%`;

  return (
    <div className="px-8 text-[1.0625rem] font-bold leading-6">
      <span className="sr-only">
        {weakens} against, {supports} for
      </span>
      <div
        aria-hidden
        className="relative h-6"
        style={{ maxWidth: total * PIXELS }}
      >
        <svg
          viewBox={`0 0 ${total} 1`}
          preserveAspectRatio="none"
          className="block size-full"
        >
          <path
            d={ticks(weakens, (place) => middle - AXIS - place - TICK)}
            className="fill-against"
          />
          <path
            d={ticks(supports, (place) => middle + AXIS + place)}
            className="fill-for"
          />
        </svg>
        <span
          className="absolute -inset-y-1.5 w-0.5 -translate-x-1/2 bg-ink"
          style={{ left: share(middle) }}
        />
        <span
          className="absolute top-0 text-against"
          style={{
            right: `calc(${share(total - middle + AXIS + lengthOf(weakens))} + 7px)`,
          }}
        >
          {weakens}
        </span>
        <span
          className="absolute top-0 text-for"
          style={{
            left: `calc(${share(middle + AXIS + lengthOf(supports))} + 7px)`,
          }}
        >
          {supports}
        </span>
      </div>
    </div>
  );
}
