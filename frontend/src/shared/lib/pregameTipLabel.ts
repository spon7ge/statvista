const ET = "America/New_York";
const TIME_RE = /(\d{1,2}):(\d{2})\s*([AaPp])\.?M\.?/;
const SLASH_DATE_RE = /\b(\d{1,2})\/(\d{1,2})\b/;
const MONTH_DATE_RE =
  /\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{1,2})\b/i;

const MONTHS: Record<string, number> = {
  jan: 1,
  january: 1,
  feb: 2,
  february: 2,
  mar: 3,
  march: 3,
  apr: 4,
  april: 4,
  may: 5,
  jun: 6,
  june: 6,
  jul: 7,
  july: 7,
  aug: 8,
  august: 8,
  sep: 9,
  sept: 9,
  september: 9,
  oct: 10,
  october: 10,
  nov: 11,
  november: 11,
  dec: 12,
  december: 12,
};

export type PregameTipLabelInput = {
  statusLabel: string;
  gameDate?: string | null;
  gameDateLabel?: string | null;
  now?: Date;
};

function etCalendarDate(now: Date): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: ET,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now);
}

function parseStartTime(statusLabel: string): string | null {
  const match = statusLabel.match(TIME_RE);
  if (!match) return null;
  const hour = String(Number(match[1]));
  const minute = match[2];
  const meridiem = match[3]?.toUpperCase() === "A" ? "AM" : "PM";
  return `${hour}:${minute} ${meridiem}`;
}

function isoDate(year: number, month: number, day: number): string | null {
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  return `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

function parseStatusDate(statusLabel: string, year: number): string | null {
  const slash = statusLabel.match(SLASH_DATE_RE);
  if (slash) {
    return isoDate(year, Number(slash[1]), Number(slash[2]));
  }
  const named = statusLabel.match(MONTH_DATE_RE);
  if (!named?.[1] || !named[2]) return null;
  const month = MONTHS[named[1].toLowerCase()];
  if (!month) return null;
  return isoDate(year, month, Number(named[2]));
}

function shortDateLabel(iso: string): string {
  const date = new Date(`${iso}T12:00:00-04:00`);
  return new Intl.DateTimeFormat("en-US", {
    timeZone: ET,
    month: "short",
    day: "numeric",
  }).format(date);
}

function dayLabel(input: PregameTipLabelInput, today: string): string {
  const labeled = input.gameDateLabel?.trim();
  if (labeled === "Today") return "Today";
  if (labeled) return labeled;

  const year = Number(today.slice(0, 4));
  const fromStatus = parseStatusDate(input.statusLabel, year);
  if (fromStatus) {
    return fromStatus === today ? "Today" : shortDateLabel(fromStatus);
  }

  // ESPN game_date is often the UTC calendar day, so only trust it when it
  // already matches the ET slate date.
  if (input.gameDate === today) return "Today";
  return "Today";
}

export function formatPregameTipLabel(input: PregameTipLabelInput): string {
  const startTime = parseStartTime(input.statusLabel);
  if (!startTime) return input.statusLabel;
  const today = etCalendarDate(input.now ?? new Date());
  return `${dayLabel(input, today)} ${startTime}`;
}
