// Puts documents on a line of weeks, or of months once there are too many
// weeks to draw. A week is named by its last day, a Sunday.

const DAY = 86_400_000;
const WEEK = 7 * DAY;
const MOST_WEEKS = 26;
const LATEST = 3;

export type DatedDocument = { id: number; published_at: string | null };

export type Timeline = {
  bins: { label: string; documents: number }[];
  // The months above the weeks, or the years above the months.
  groups: { label: string; start: number; size: number }[];
  binOf: Record<number, number>;
  // The newest documents, and the bin the first of them is in. Null when there
  // are too few documents to set the newest apart.
  latest: { ids: number[]; from: number } | null;
};

const MONTH = new Intl.DateTimeFormat("en-GB", {
  month: "long",
  timeZone: "UTC",
});
const SHORT_MONTH = new Intl.DateTimeFormat("en-GB", {
  month: "short",
  timeZone: "UTC",
});
const FULL_DATE = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});

export function formatDate(value: string | null) {
  const time = value ? Date.parse(value) : NaN;
  return Number.isNaN(time) ? "No date" : FULL_DATE.format(time);
}

function group(labels: string[]) {
  const groups: Timeline["groups"] = [];
  labels.forEach((label, index) => {
    const last = groups.at(-1);
    if (last?.label === label) last.size += 1;
    else groups.push({ label, start: index, size: 1 });
  });
  return groups;
}

export function buildTimeline(documents: DatedDocument[]): Timeline | null {
  const dated = documents
    .map(({ id, published_at }) => ({
      id,
      time: published_at ? Date.parse(published_at) : NaN,
    }))
    .filter(({ time }) => !Number.isNaN(time))
    .sort((a, b) => a.time - b.time || a.id - b.id);
  if (!dated.length) return null;

  const sunday = (time: number) =>
    time + ((7 - new Date(time).getUTCDay()) % 7) * DAY;
  const month = (time: number) => {
    const date = new Date(time);
    return date.getUTCFullYear() * 12 + date.getUTCMonth();
  };

  const first = dated[0].time;
  const last = dated[dated.length - 1].time;
  const weeks = (sunday(last) - sunday(first)) / WEEK + 1;
  const byWeek = weeks <= MOST_WEEKS;
  const place = (time: number) =>
    byWeek
      ? (sunday(time) - sunday(first)) / WEEK
      : month(time) - month(first);
  const starts = Array.from({ length: place(last) + 1 }, (_, index) => {
    if (byWeek) return new Date(sunday(first) + index * WEEK);
    const count = month(first) + index;
    return new Date(Date.UTC(Math.floor(count / 12), count % 12));
  });

  const bins = starts.map((date) => ({
    label: byWeek ? String(date.getUTCDate()) : SHORT_MONTH.format(date),
    documents: 0,
  }));
  const binOf: Record<number, number> = {};
  for (const { id, time } of dated) {
    binOf[id] = place(time);
    bins[binOf[id]].documents += 1;
  }

  const newest = dated.slice(-LATEST);

  return {
    bins,
    groups: group(
      starts.map((date) =>
        byWeek ? MONTH.format(date) : String(date.getUTCFullYear()),
      ),
    ),
    binOf,
    latest:
      dated.length > LATEST
        ? { ids: newest.map(({ id }) => id), from: binOf[newest[0].id] }
        : null,
  };
}
