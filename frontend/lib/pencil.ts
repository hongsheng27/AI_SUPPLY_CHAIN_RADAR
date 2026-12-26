// Coloured-pencil strokes on a canvas. Every stroke is made of many thin lines
// and then has some paper grain rubbed out of it. The seed decides how it
// wobbles, so the same mark looks the same each time it is drawn.

export type PencilColour = "for" | "against" | "ink";
export type Point = [x: number, y: number];

const COLOURS: Record<PencilColour, string> = {
  for: "26,70,200",
  against: "208,48,24",
  ink: "38,40,46",
};

function randomFrom(seed: number) {
  let state = seed | 0;

  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let mixed = Math.imul(state ^ (state >>> 15), 1 | state);
    mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed;
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
  };
}

// Sizes the canvas for the screen's pixels and clears it.
export function preparePaper(
  canvas: HTMLCanvasElement,
  width: number,
  height: number,
) {
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const paper = canvas.getContext("2d");
  paper?.setTransform(ratio, 0, 0, ratio, 0, 0);
  return paper;
}

// One stroke through the points. `progress` draws only the first part of it.
export function drawPencil(
  paper: CanvasRenderingContext2D,
  points: Point[],
  width: number,
  colour: PencilColour,
  seed: number,
  progress = 1,
) {
  if (progress <= 0) return;

  const random = randomFrom(seed * 7919 + 13);
  const segments = points.slice(1).map((end, index) => {
    const start = points[index];
    return {
      start,
      end,
      from: 0,
      length: Math.hypot(end[0] - start[0], end[1] - start[1]) || 0.001,
    };
  });
  let length = 0;
  for (const segment of segments) {
    segment.from = length;
    length += segment.length;
  }

  // The point at a distance along the stroke, and the direction across it.
  const at = (distance: number) => {
    const { start, end, from, length: part } =
      segments.find((s) => distance <= s.from + s.length) ??
      segments[segments.length - 1];
    const share = (distance - from) / part;
    return {
      x: start[0] + (end[0] - start[0]) * share,
      y: start[1] + (end[1] - start[1]) * share,
      acrossX: -(end[1] - start[1]) / part,
      acrossY: (end[0] - start[0]) / part,
    };
  };

  const drawn = length * progress;
  const lines = Math.max(4, Math.round(width * 3.4));
  const steps = Math.max(5, Math.round(length / 7));
  const bow = (random() - 0.5) * width * 0.5;

  paper.lineCap = "round";
  for (let line = 0; line < lines; line += 1) {
    const offset =
      (line / (lines - 1) - 0.5) * width * (0.86 + random() * 0.24);
    const begin = random() * 2.4;
    const end = drawn - random() * 2.6;
    const strength = 0.2 + random() * 0.42;
    const phase = random() * 6.3;

    paper.beginPath();
    for (let step = 0; step <= steps; step += 1) {
      const distance = Math.max(0, begin + ((end - begin) * step) / steps);
      const { x, y, acrossX, acrossY } = at(Math.min(distance, length));
      const shift =
        offset +
        Math.sin((distance / length) * Math.PI) * bow +
        Math.sin(distance * 0.35 + phase) * 0.35;
      if (step) paper.lineTo(x + acrossX * shift, y + acrossY * shift);
      else paper.moveTo(x + acrossX * shift, y + acrossY * shift);
    }
    paper.strokeStyle = `rgba(${COLOURS[colour]},${strength})`;
    paper.lineWidth = 0.7 + random() * 0.6;
    paper.stroke();
  }

  paper.globalCompositeOperation = "destination-out";
  paper.fillStyle = "rgba(0,0,0,.62)";
  for (let grain = (drawn * width) / 7; grain > 0; grain -= 1) {
    const { x, y, acrossX, acrossY } = at(random() * drawn);
    const shift = (random() - 0.5) * width * 1.05;
    const size = 0.35 + random() * 0.65;
    paper.fillRect(x + acrossX * shift, y + acrossY * shift, size, size);
  }
  paper.globalCompositeOperation = "source-over";
}

// The points of a ring drawn by hand: a little more than one turn.
export function pencilRing(
  x: number,
  y: number,
  radiusX: number,
  radiusY: number,
  seed: number,
  around: "stroke" | "card" = "stroke",
): Point[] {
  const random = randomFrom(seed);
  const begin = -2.2 + random() * 0.4;
  // Around a card the ring is squarer, so that it stays off the card's corners.
  const bend = (value: number) =>
    around === "card" ? Math.sign(value) * Math.sqrt(Math.abs(value)) : value;

  return Array.from({ length: 41 }, (_, step) => {
    const angle = begin + (step / 40) * 7.1;
    const drift = 1 + (step / 40 - 0.5) * 0.13;
    return [
      x + bend(Math.cos(angle)) * radiusX * drift + (random() - 0.5) * 0.5,
      y + bend(Math.sin(angle)) * radiusY * drift + (random() - 0.5) * 0.5,
    ];
  });
}

// Strokes counted by hand: four upright, the fifth across them. `index` is the
// stroke's place in its group; the points start from the group's left edge.
export function tallyStroke(
  index: number,
  left: number,
  top: number,
  gap: number,
  tall: number,
  seed: number,
): Point[] {
  const random = randomFrom(seed);
  const tilt = (random() - 0.5) * 0.17 * gap;
  const sway = tall * 0.09;

  if (index === 4) {
    return [
      [left - gap * 0.7, top + tall * 0.76 + tilt],
      [left + gap * 3.8, top + tall * 0.2 + tilt],
    ];
  }
  return [
    [left + index * gap + gap * 0.17 + tilt, top + (random() - 0.5) * sway],
    [left + index * gap - gap * 0.11 + tilt, top + tall + (random() - 0.5) * sway],
  ];
}

export const easeOut = (value: number) =>
  1 - Math.pow(1 - Math.max(0, Math.min(1, value)), 2.2);

export const prefersStill = () =>
  window.matchMedia("(prefers-reduced-motion: reduce)").matches;
