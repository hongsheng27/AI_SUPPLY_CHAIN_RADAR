// Times the API returns without a zone. Both databases write them in UTC:
// Postgres runs with TimeZone Etc/UTC and SQLite's CURRENT_TIMESTAMP is UTC.
// So they are read as UTC and shown in the local zone of the machine serving
// the page, which for this app is the user's own.

export function parseStored(value: string | null): Date | null {
  if (!value) return null;
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(value);
  const date = new Date(hasZone ? value : `${value}Z`);

  return Number.isNaN(date.getTime()) ? null : date;
}

function localDayKey(date: Date) {
  return `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
}

export function isSameLocalDay(value: string | null, now: Date) {
  const date = parseStored(value);
  return date !== null && localDayKey(date) === localDayKey(now);
}

const DAY = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
});

const DAY_TIME = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

const TIME = new Intl.DateTimeFormat("en-US", {
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

export function formatLocalDay(date: Date) {
  return DAY.format(date);
}

export function formatStoredLocal(
  value: string | null,
  fallback = "not recorded",
) {
  const date = parseStored(value);
  return date ? DAY_TIME.format(date) : fallback;
}

export function formatStoredTime(value: string | null) {
  const date = parseStored(value);
  return date ? TIME.format(date) : "time not recorded";
}
