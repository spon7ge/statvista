const ET = "America/New_York";

export function defaultNflGameDate(today: string, dates: string[]): string {
  if (dates.length === 0) return today;
  if (dates.includes(today)) return today;
  const next = dates.find((date) => date > today);
  return next ?? dates[dates.length - 1]!;
}

export function resolveNflGameDate(
  requested: string | null,
  today: string,
  dates: string[],
): string {
  if (requested && dates.includes(requested)) return requested;
  return defaultNflGameDate(today, dates);
}

export function shiftNflGameDate(
  selected: string,
  dates: string[],
  delta: -1 | 1,
): string {
  const index = dates.indexOf(selected);
  if (index === -1) return selected;
  return dates[index + delta] ?? selected;
}

export function formatNflMatchupNavLabel(dateIso: string, today: string): string {
  if (dateIso === today) return "Today";
  const date = new Date(`${dateIso}T12:00:00-04:00`);
  return new Intl.DateTimeFormat("en-US", {
    timeZone: ET,
    weekday: "short",
    month: "short",
    day: "numeric",
  }).format(date);
}
