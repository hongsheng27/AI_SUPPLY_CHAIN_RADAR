// Finds a quote in the document it came from. A quote is shown as the source's
// own words only where the document has it word for word.

export type QuoteContext = { before: string; after: string };

const REACH = 170;

function tail(text: string) {
  if (text.length <= REACH) return text.trimStart();
  const cut = text.slice(-REACH);
  const sentence = cut.search(/[.!?。！？]\s*\S/);
  if (sentence >= 0) return cut.slice(sentence + 1).trimStart();
  return `… ${cut.slice(cut.indexOf(" ") + 1)}`;
}

function head(text: string) {
  if (text.length <= REACH) return text.trimEnd();
  const cut = text.slice(0, REACH);
  const sentence = Math.max(
    ...[". ", "! ", "? ", "。"].map((end) => cut.lastIndexOf(end)),
  );
  if (sentence > 0) return cut.slice(0, sentence + 1);
  return `${cut.slice(0, cut.lastIndexOf(" "))} …`;
}

// The words around the quote; null when the document does not have the quote
// word for word. They come from its own paragraph, or from the next one over
// when the quote is a paragraph by itself; a line break then stands between.
export function findQuote(
  text: string | null,
  quote: string | null,
): QuoteContext | null {
  if (!text || !quote) return null;
  const start = text.indexOf(quote);
  if (start < 0) return null;

  const above = text.slice(0, start).split("\n");
  const below = text.slice(start + quote.length).split("\n");
  const own = {
    before: tail(above[above.length - 1]),
    after: head(below[0]),
  };
  if (own.before.trim() || own.after.trim()) return own;

  const previous = above.findLast((line) => line.trim());
  const next = below.find((line) => line.trim());
  return {
    before: previous ? `${tail(previous)}\n` : "",
    after: next ? `\n${head(next)}` : "",
  };
}

export type Segment = { text: string; ids: number[] };
export type Paragraph = { segments: Segment[]; starts: number[] };

// The document cut into paragraphs, and each paragraph into pieces that say
// which quotes cover them. Quotes may overlap. `starts` lists the quotes that
// begin in the paragraph, in reading order; `missing` those not found.
export function markDocument(
  text: string,
  quotes: { id: number; quote: string | null }[],
): { paragraphs: Paragraph[]; missing: number[] } {
  const missing: number[] = [];
  const found: { id: number; start: number; end: number }[] = [];

  for (const { id, quote } of quotes) {
    const start = quote ? text.indexOf(quote) : -1;
    if (quote && start >= 0) found.push({ id, start, end: start + quote.length });
    else missing.push(id);
  }
  found.sort((a, b) => a.start - b.start || a.id - b.id);

  const paragraphs: Paragraph[] = [];
  let from = 0;
  for (const line of text.split("\n")) {
    const to = from + line.length;
    const inside = found.filter(({ start, end }) => start < to && end > from);

    if (line.trim()) {
      const cuts = new Set([from, to]);
      for (const { start, end } of inside) {
        cuts.add(Math.max(start, from));
        cuts.add(Math.min(end, to));
      }
      const edges = [...cuts].sort((a, b) => a - b);
      paragraphs.push({
        segments: edges.slice(1).map((end, index) => ({
          text: text.slice(edges[index], end),
          ids: inside
            .filter((quote) => quote.start < end && quote.end > edges[index])
            .map(({ id }) => id),
        })),
        starts: inside.filter(({ start }) => start >= from).map(({ id }) => id),
      });
    }
    from = to + 1;
  }

  return { paragraphs, missing };
}
