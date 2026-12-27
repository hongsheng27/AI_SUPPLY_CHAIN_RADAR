// Times the API returns without a zone. Both databases write them in UTC:
// Postgres runs with TimeZone Etc/UTC and SQLite's CURRENT_TIMESTAMP is UTC.
// So they are read as UTC and shown in the local zone of the machine serving
// the page, which for this app is the user's own.

function parseStored(value: string | null): Date | null {
  if (!value) return null;
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(value);
  const date = new Date(hasZone ? value : `${value}Z`);

  return Number.isNaN(date.getTime()) ? null : date;
}

const DAY_TIME = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "long",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

export function formatStoredLocal(
  value: string | null,
  fallback = "not recorded",
) {
  const date = parseStored(value);
  return date ? DAY_TIME.format(date) : fallback;
}
