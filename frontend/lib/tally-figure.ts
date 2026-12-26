// The drawing behind the thesis page: every judged signal is one pencil stroke
// above or below a line of weeks. Where the strokes go is worked out first and
// separately, because the page also needs the figure's height.

import {
  drawPencil,
  easeOut,
  pencilRing,
  prefersStill,
  preparePaper,
  tallyStroke,
  type Point,
} from "@/lib/pencil";
import type { ImpactWeight } from "@/lib/api/workspace-contract";

export type TallyMark = {
  id: number;
  bin: number;
  side: "for" | "against";
  weight: ImpactWeight;
};

type Stroke = {
  id: number;
  points: Point[];
  width: number;
  side: TallyMark["side"];
  // When its drawing starts, in milliseconds.
  wait: number;
  // Where a ring around it goes, and where a pointer has to be to mean it.
  ring: { x: number; y: number; radiusX: number; radiusY: number };
  hit: Point;
};

export type TallyLayout = {
  width: number;
  height: number;
  axis: number;
  strokes: Map<number, Stroke>;
  bracket: { from: number; to: number; y: number } | null;
};

// Strokes in the first and last week reach a little past the figure's edges.
export const TALLY_MARGIN = 20;

const ROW = 44;
const TALL = 34;
const LEGEND = 33;
// The label and the bracket for the newest documents.
const BRACKET_ROOM = 92;
const STROKE_WIDTH: Record<ImpactWeight, number> = {
  high: 6.6,
  medium: 4.3,
  low: 2.6,
  unknown: 2.6,
};

export function layoutTally({
  marks,
  bins,
  width,
  head,
  bracketFrom,
}: {
  marks: TallyMark[];
  bins: number;
  width: number;
  // The room the dates and page icons take at the top.
  head: number;
  bracketFrom: number | null;
}): TallyLayout {
  const columns = Array.from({ length: bins }, () => ({
    for: [] as TallyMark[],
    against: [] as TallyMark[],
  }));
  for (const mark of marks) columns[mark.bin][mark.side].push(mark);

  const rows = (list: TallyMark[]) => Math.ceil(list.length / 5);
  const axis = head + 232;
  const room = (bin: number) =>
    axis - 9 - head - (bracketFrom !== null && bin >= bracketFrom ? BRACKET_ROOM : 10);
  // Every row is as tall as the fullest week allows.
  const row = Math.min(
    ROW,
    ...columns.map((column, bin) => room(bin) / Math.max(1, rows(column.for))),
  );
  const tall = (row * TALL) / ROW;
  const below = Math.max(1, ...columns.map((column) => rows(column.against)));
  const binWidth = width / bins;
  const gap = Math.min(14, binWidth / 6.2);
  const strokes: TallyLayout["strokes"] = new Map();

  columns.forEach((column, bin) => {
    for (const side of ["for", "against"] as const) {
      const list = column[side];
      const groupWidth = list.length < 5 ? (list.length - 1) / 2 : 1.55;
      const left = TALLY_MARGIN + binWidth * (bin + 0.5) - gap * groupWidth;

      list.forEach((mark, index) => {
        const line = Math.floor(index / 5);
        const place = index % 5;
        const top =
          side === "for" ? axis - 9 - line * row - tall : axis + 9 + line * row;
        const points = tallyStroke(place, left, top, gap, tall, mark.id);
        const across = place === 4;
        const middle: Point = [
          across ? left + gap * 1.5 : left + place * gap,
          top + tall / 2,
        ];

        strokes.set(mark.id, {
          id: mark.id,
          points,
          width: STROKE_WIDTH[mark.weight] * Math.min(1, gap / 12),
          side,
          wait: bin * 70 + index * 26,
          ring: {
            x: middle[0],
            y: middle[1],
            radiusX: across ? gap * 3.1 : gap * 0.95 + 2,
            radiusY: across ? tall / 2 : tall / 2 + 8,
          },
          // The crossing stroke is picked at its free end.
          hit: across ? [points[1][0], middle[1]] : middle,
        });
      });
    }
  });

  return {
    width,
    height: axis + 9 + below * row + LEGEND,
    axis,
    strokes,
    bracket:
      bracketFrom === null
        ? null
        : {
            from: TALLY_MARGIN + binWidth * bracketFrom + 8,
            to: TALLY_MARGIN + width - 6,
            y: head + 72,
          },
  };
}

// The stroke nearest to a point of the figure, or null when none is close.
export function strokeAt(layout: TallyLayout, x: number, y: number) {
  let nearest: number | null = null;
  let distance = 46;

  for (const { id, hit } of layout.strokes.values()) {
    const away =
      Math.abs(hit[0] - TALLY_MARGIN - x) + Math.abs(hit[1] - y) * 0.7;
    if (away < distance) {
      distance = away;
      nearest = id;
    }
  }
  return nearest;
}

const STROKE_TIME = 190;
const RING_TIME = 330;
const LEAD_WAIT = 240;
const LEAD_TIME = 260;

// Draws a layout, stroke by stroke the first time, and the ring around the
// chosen stroke. The strokes are kept on a second canvas, so that moving the
// ring does not draw them all again.
export class TallyFigure {
  private readonly strokesCanvas = document.createElement("canvas");
  private layout: TallyLayout | null = null;
  private chosen: number | null = null;
  private strokesSince = 0;
  private ringSince = 0;
  private strokesDone = false;
  private frame = 0;

  constructor(private readonly canvas: HTMLCanvasElement) {}

  show(layout: TallyLayout, chosen: number | null, animate: boolean) {
    const still = !animate || prefersStill();
    this.layout = layout;
    this.chosen = chosen;
    this.strokesDone = false;
    this.strokesSince = still ? -Infinity : performance.now();
    this.ringSince = still ? -Infinity : this.strokesSince + 1150;
    this.run();
  }

  choose(id: number | null) {
    if (id === this.chosen) return;
    this.chosen = id;
    this.ringSince = prefersStill() ? -Infinity : performance.now();
    this.run();
  }

  stop() {
    cancelAnimationFrame(this.frame);
  }

  private run() {
    cancelAnimationFrame(this.frame);
    const step = () => {
      if (this.paint(performance.now())) this.frame = requestAnimationFrame(step);
    };
    step();
  }

  // Returns whether there is more to draw.
  private paint(now: number) {
    if (!this.layout) return false;
    const { layout } = this;
    const width = layout.width + TALLY_MARGIN * 2;

    if (!this.strokesDone) {
      const paper = preparePaper(this.strokesCanvas, width, layout.height);
      if (!paper) return false;
      const time = now - this.strokesSince;
      let last = 0;

      for (const { id, points, width: thick, side, wait } of layout.strokes.values()) {
        last = Math.max(last, wait + STROKE_TIME);
        drawPencil(paper, points, thick, side, id, easeOut((time - wait) / STROKE_TIME));
      }
      if (layout.bracket) {
        const { from, to, y } = layout.bracket;
        last = Math.max(last, 1370);
        drawPencil(
          paper,
          [
            [from, y + 11],
            [from, y],
            [to, y - 1],
            [to, y + 10],
          ],
          2.2,
          "ink",
          77,
          easeOut((time - 950) / 420),
        );
      }
      this.strokesDone = time >= last;
    }

    const paper = preparePaper(this.canvas, width, layout.height);
    if (!paper) return false;
    paper.save();
    paper.setTransform(1, 0, 0, 1, 0, 0);
    if (this.strokesCanvas.width && this.strokesCanvas.height) {
      paper.drawImage(this.strokesCanvas, 0, 0);
    }
    paper.restore();

    const stroke = this.chosen === null ? null : layout.strokes.get(this.chosen);
    if (!stroke) return !this.strokesDone;

    const time = now - this.ringSince;
    const { x, y, radiusX, radiusY } = stroke.ring;
    drawPencil(
      paper,
      pencilRing(x, y, radiusX, radiusY, stroke.id),
      2.1,
      "ink",
      stroke.id + 40,
      easeOut(time / RING_TIME),
    );
    // Down to the sentence below the figure.
    drawPencil(
      paper,
      [
        [x + 1, y + radiusY + 2],
        [x - 1, layout.height - 2],
      ],
      1.9,
      "ink",
      stroke.id + 60,
      easeOut((time - LEAD_WAIT) / LEAD_TIME),
    );
    return !this.strokesDone || time < LEAD_WAIT + LEAD_TIME;
  }
}
