"use client";

import { useCallback, useEffect, useRef } from "react";

import {
  drawPencil,
  preparePaper,
  tallyStroke,
  type PencilColour,
} from "@/lib/pencil";

type Draw = (
  paper: CanvasRenderingContext2D,
  width: number,
  height: number,
) => void;

// A canvas that redraws itself whenever its size changes. Pass a `draw` that
// stays the same function between renders.
export function PencilCanvas({
  draw,
  className,
}: {
  draw: Draw;
  className: string;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    // Also runs once as soon as it starts watching.
    const observer = new ResizeObserver(() => {
      const { clientWidth: width, clientHeight: height } = canvas;
      if (!width || !height) return;
      const paper = preparePaper(canvas, width, height);
      if (paper) draw(paper, width, height);
    });
    observer.observe(canvas);
    return () => observer.disconnect();
  }, [draw]);

  return <canvas ref={canvasRef} aria-hidden className={className} />;
}

export function PencilArrow({ seed = 1 }: { seed?: number }) {
  const draw = useCallback<Draw>(
    (paper) => {
      drawPencil(
        paper,
        [
          [2, 12.5 + (seed % 3)],
          [25, 11.5],
          [49, 12],
        ],
        2.4,
        "ink",
        seed + 4,
      );
      drawPencil(
        paper,
        [
          [41, 5.5],
          [50, 12],
          [42, 19],
        ],
        2.4,
        "ink",
        seed + 8,
      );
    },
    [seed],
  );

  return <PencilCanvas draw={draw} className="h-6 w-[54px] shrink-0" />;
}

// The widest gap between two strokes that still fits this many of them.
function fitGap(count: number, room: number, widest: number) {
  const groups = Math.ceil(count / 5);
  return Math.min(widest, room / Math.max(groups * 5.6, 1));
}

function drawTally(
  paper: CanvasRenderingContext2D,
  count: number,
  left: number,
  height: number,
  gap: number,
  colour: PencilColour,
  seed: number,
) {
  const tall = height - 8;

  for (let index = 0; index < count; index += 1) {
    const group = left + Math.floor(index / 5) * gap * 5.6;
    drawPencil(
      paper,
      tallyStroke(index % 5, group, 4, gap, tall, seed + index),
      Math.min(2.6, gap * 0.42),
      colour,
      seed + index,
    );
  }
}

// Signals counted in fives: one stroke, one signal. `most` is the largest count
// in the list, so that the rows of one list share a scale.
export function PencilTally({
  count,
  most,
  seed = 1,
  className,
}: {
  count: number;
  most: number;
  seed?: number;
  className: string;
}) {
  const draw = useCallback<Draw>(
    (paper, width, height) => {
      const gap = fitGap(most, width - 8, 6);
      drawTally(paper, count, gap, height, gap, "ink", seed);
    },
    [count, most, seed],
  );

  return <PencilCanvas draw={draw} className={className} />;
}

// Against to the left of the line, for to the right of it.
export function PencilBalance({
  supports,
  weakens,
  most,
  seed = 1,
}: {
  supports: number;
  weakens: number;
  // The largest count in the list on each side, so that the rows of one list
  // share a scale and their middle lines stand above each other.
  most: { supports: number; weakens: number };
  seed?: number;
}) {
  const draw = useCallback<Draw>(
    (paper, width, height) => {
      const groups = (count: number) => Math.max(1, Math.ceil(count / 5));
      const total = (groups(most.supports) + groups(most.weakens)) * 5;
      const gap = fitGap(total, width - 26, 7);
      const middle = groups(most.weakens) * gap * 5.6 + 10;
      const left = middle - 6 - groups(weakens) * gap * 5.6 + gap;
      // A group that is not full stands next to the line, not away from it.
      const slack = weakens % 5 ? (5 - (weakens % 5)) * gap : 0;

      drawTally(paper, weakens, left + slack, height, gap, "against", seed);
      drawPencil(
        paper,
        [
          [middle + 1, 1],
          [middle, height - 1],
        ],
        2,
        "ink",
        seed + 500,
      );
      drawTally(
        paper,
        supports,
        middle + 8 + gap,
        height,
        gap,
        "for",
        seed + 100,
      );
    },
    [supports, weakens, most.supports, most.weakens, seed],
  );

  return <PencilCanvas draw={draw} className="h-9 w-full" />;
}

// A red line under the words it is placed in; they need `relative`.
export function PencilUnderline() {
  const draw = useCallback<Draw>((paper, width) => {
    drawPencil(
      paper,
      [
        [3, 8],
        [width * 0.45, 5],
        [width - 4, 7],
      ],
      4.5,
      "against",
      12,
    );
  }, []);

  return (
    <PencilCanvas
      draw={draw}
      className="absolute inset-x-0 top-[calc(100%-0.22em)] h-3.5 w-full"
    />
  );
}
