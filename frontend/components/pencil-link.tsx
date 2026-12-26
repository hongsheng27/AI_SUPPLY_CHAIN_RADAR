"use client";

import { type RefObject, useEffect, useRef } from "react";

import {
  drawPencil,
  easeOut,
  pencilRing,
  prefersStill,
  preparePaper,
  type Point,
} from "@/lib/pencil";

const PAD = 24;
const RING = 13.5;

// A pencil ring around one element, a line from it to another, and a ring
// around that one. The line leaves the text through the space under its row and
// crosses to the other column only after `rail`, the right edge of the text.
// On a narrow screen the two stand above each other: then only the rings are
// drawn. The canvas covers just the area between the two.
export function PencilLink({
  areaRef,
  from,
  to,
  rail,
  seed,
  ringed = true,
}: {
  // The positioned element that holds everything the line touches.
  areaRef: RefObject<HTMLElement | null>;
  // Selectors, looked up inside the area.
  from: string;
  to: string;
  rail: string;
  seed: number;
  // Without a ring the line starts where the first element's text ends.
  ringed?: boolean;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const area = areaRef.current;
    const canvas = canvasRef.current;
    if (!area || !canvas) return;
    let frame = 0;

    const draw = (since: number) => {
      const start = [...area.querySelectorAll(from)].at(-1)?.getClientRects();
      const end = area.querySelector(to);
      const edge = area.querySelector(rail);
      if (!start?.length || !end || !edge) {
        canvas.width = 0;
        return;
      }

      const base = area.getBoundingClientRect();
      const box = ({ left, right, top, height }: DOMRect) => {
        return {
          left: left - base.left,
          right: right - base.left,
          x: (left + right) / 2 - base.left,
          y: top + height / 2 - base.top,
        };
      };
      const a = box(start[start.length - 1]);
      if (!ringed) a.x = a.right - 12;
      const b = box(end.getBoundingClientRect());
      const textEnd = box(edge.getBoundingClientRect()).right;
      const railX = textEnd - (ringed ? 40 : 0);
      const beside = b.left > textEnd - 10;

      const left = Math.min(a.x, b.x) - PAD;
      const top = Math.min(a.y, b.y) - PAD;
      const width = Math.abs(a.x - b.x) + PAD * 2;
      const height = Math.abs(a.y - b.y) + PAD * 2;
      canvas.style.cssText = `left:${left}px;top:${top}px;width:${width}px;height:${height}px`;

      const line: Point[] = [];
      if (beside) {
        const y = a.y + 15;
        line.push([a.x + 9, y - 4], [a.x + 22, y]);
        if (railX > a.x + 40) line.push([railX, y + 1]);
        const x = Math.max(railX, a.x + 24);
        for (let step = 1; step <= 12; step += 1) {
          const share = step / 12;
          const eased = share * share * (3 - 2 * share);
          line.push([
            x + (b.x - 12 - x) * share,
            y + 1 + (b.y - y - 1) * eased,
          ]);
        }
      }

      const paint = () => {
        const time = performance.now() - since;
        const paper = preparePaper(canvas, width, height);
        if (!paper) return;
        paper.translate(-left, -top);
        const ring = (at: { x: number; y: number }, own: number) =>
          pencilRing(at.x, at.y, RING, RING - 0.5, seed + own);
        if (ringed) {
          drawPencil(paper, ring(a, 20), 2.2, "ink", seed + 30, easeOut(time / 300));
        }
        if (beside) {
          drawPencil(paper, line, 1.9, "ink", seed + 50, easeOut((time - 230) / 480));
        }
        const wait = beside ? 640 : 250;
        drawPencil(
          paper,
          ring(b, 60),
          2.2,
          "ink",
          seed + 70,
          easeOut((time - wait) / 280),
        );
        if (time < 1000) frame = requestAnimationFrame(paint);
      };
      cancelAnimationFrame(frame);
      paint();
    };

    let since = prefersStill() ? -Infinity : performance.now();
    draw(since);
    // Text that wraps differently moves both ends; the line follows at once.
    const observer = new ResizeObserver(() => {
      draw(since);
      since = Math.min(since, performance.now() - 1000);
    });
    observer.observe(area);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [areaRef, from, to, rail, seed, ringed]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden
      className="pointer-events-none absolute max-w-none"
    />
  );
}
