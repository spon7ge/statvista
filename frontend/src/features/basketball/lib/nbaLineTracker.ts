import { elapsedSeconds } from "./liveWinProbabilityChart";
import { formatAmericanOdds } from "./wnbaOddsBoard";

export type TrackerMarket = "spread" | "total-over" | "total-under" | "money";

export type PriceCandidate = {
  book: string;
  line: number | null;
  price: number | null;
};

export type TrackerBookLines = {
  sportsbook: string;
  homeSpread: number | null;
  awaySpread: number | null;
  total: number | null;
  homeMoney: number | null;
  awayMoney: number | null;
};

export type LineTrackerInput = {
  away: string;
  home: string;
  status: string;
  awayScore: number | null;
  homeScore: number | null;
  period: number | null;
  clock: string | null;
  lines: TrackerBookLines;
  league?: "nba" | "nfl" | "mlb";
};

export type SpreadTrack = {
  left: string;
  right: string | null;
  margin: number | null;
  tick: number;
  dot: number | null;
  ariaLabel: string;
};

export type TotalTrack = {
  left: string;
  right: string | null;
  scored: number | null;
  pace: number | null;
  line: number;
  scale: number;
  moreToGo: string | null;
  scoredLabel: string | null;
  ariaLabel: string;
};

export type MoneyTrack = {
  left: string;
  right: string | null;
  underdog: string | null;
};

export type LineTrackerModel = {
  sportsbook: string;
  pace: number | null;
  spread: SpreadTrack | null;
  total: TotalTrack | null;
  money: MoneyTrack | null;
};

const TRACKER_BOOKS = [
  "pinnacle",
  "draftkings",
  "fanduel",
  "betmgm",
  "novig",
] as const;

const NBA_QUARTER_SECONDS = 12 * 60;
const REGULATION_SECONDS = 48 * 60;
const PACE_AFTER_SECONDS = 6 * 60;
const SPREAD_CLAMP = 20;

export function easternDateFromKickoff(
  kickoff: string | null | undefined,
): string | null {
  if (!kickoff) return null;
  const timestamp = new Date(kickoff);
  if (Number.isNaN(timestamp.getTime())) return null;
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(timestamp);
}

function formatLine(line: number): string {
  if (line > 0) return `+${line}`;
  return String(line);
}

export function openingCaption(
  current: { line: number | null; price: number | null },
  open: { line: number | null; price: number | null } | null | undefined,
  opts?: { signed?: boolean },
): string | null {
  if (!open) return null;
  if (current.line != null && open.line != null && current.line !== open.line) {
    const label =
      opts?.signed === false
        ? String(open.line)
        : formatLine(open.line);
    return `from ${label}`;
  }
  if (
    current.price != null &&
    open.price != null &&
    current.price !== open.price
  ) {
    return `from ${formatAmericanOdds(open.price)}`;
  }
  return null;
}

function betterSpread(a: PriceCandidate, b: PriceCandidate): number {
  if ((a.line ?? -Infinity) !== (b.line ?? -Infinity)) {
    return (b.line ?? -Infinity) - (a.line ?? -Infinity);
  }
  return (b.price ?? -Infinity) - (a.price ?? -Infinity);
}

function betterOver(a: PriceCandidate, b: PriceCandidate): number {
  if ((a.line ?? Infinity) !== (b.line ?? Infinity)) {
    return (a.line ?? Infinity) - (b.line ?? Infinity);
  }
  return (b.price ?? -Infinity) - (a.price ?? -Infinity);
}

function betterUnder(a: PriceCandidate, b: PriceCandidate): number {
  if ((a.line ?? -Infinity) !== (b.line ?? -Infinity)) {
    return (b.line ?? -Infinity) - (a.line ?? -Infinity);
  }
  return (b.price ?? -Infinity) - (a.price ?? -Infinity);
}

function betterMoney(a: PriceCandidate, b: PriceCandidate): number {
  return (b.price ?? -Infinity) - (a.price ?? -Infinity);
}

export function bestPriceKeys(
  market: TrackerMarket,
  cells: PriceCandidate[],
): string[] {
  const eligible = cells.filter((cell) => {
    if (cell.price == null) return false;
    if (market === "money") return true;
    return cell.line != null;
  });
  const booksWithMarket = new Set(
    cells
      .filter((cell) => (market === "money" ? cell.price != null : cell.line != null))
      .map((cell) => cell.book),
  );
  if (booksWithMarket.size <= 1 || eligible.length === 0) return [];

  const compare =
    market === "spread"
      ? betterSpread
      : market === "total-over"
        ? betterOver
        : market === "total-under"
          ? betterUnder
          : betterMoney;
  const ranked = [...eligible].sort(compare);
  const winner = ranked[0];
  return ranked
    .filter((cell) => compare(cell, winner) === 0)
    .map((cell) => cell.book);
}

function marketCount(book: TrackerBookLines): number {
  let count = 0;
  if (book.homeSpread != null && book.awaySpread != null) count += 1;
  if (book.total != null) count += 1;
  if (book.homeMoney != null && book.awayMoney != null) count += 1;
  return count;
}

function hasAllMarkets(book: TrackerBookLines): boolean {
  return marketCount(book) === 3;
}

export function pickTrackerBook(
  books: TrackerBookLines[],
): TrackerBookLines | null {
  if (books.length === 0) return null;
  for (const name of TRACKER_BOOKS) {
    const match = books.find(
      (book) => book.sportsbook === name && hasAllMarkets(book),
    );
    if (match) return match;
  }
  const complete = books.find((book) => hasAllMarkets(book));
  if (complete) return complete;
  return [...books].sort((a, b) => marketCount(b) - marketCount(a))[0] ?? null;
}

function formatSpreadLabel(home: string, away: string, homeSpread: number): string {
  if (homeSpread === 0) return "Pick'em";
  if (homeSpread < 0) return `${home} ${formatLine(homeSpread)}`;
  return `${away} ${formatLine(-homeSpread)}`;
}

function coveringText(
  cover: number,
  home: string,
  away: string,
  final: boolean,
): string {
  if (cover === 0) return final ? "Push" : "Right on the number";
  const team = cover > 0 ? home : away;
  const amount = Math.abs(cover);
  return final ? `${team} covered by ${amount}` : `${team} covering by ${amount}`;
}

function totalLiveText(
  scored: number,
  line: number,
  pace: number | null,
): string {
  if (scored > line) return "Over has hit";
  if (pace != null) return `On pace for ${pace}`;
  return `${scored} scored`;
}

function totalFinalText(scored: number, line: number): string {
  if (scored === line) return "Push";
  if (scored > line) return `Over by ${scored - line}`;
  return `Under by ${line - scored}`;
}

function moneyFavorite(
  home: string,
  away: string,
  homeMoney: number,
  awayMoney: number,
): { team: string; price: number; dog: string; dogPrice: number } {
  if (homeMoney <= awayMoney) {
    return { team: home, price: homeMoney, dog: away, dogPrice: awayMoney };
  }
  return { team: away, price: awayMoney, dog: home, dogPrice: homeMoney };
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}

export function nbaPace(input: {
  scored: number;
  period: number | null;
  clock: string | null;
}): number | null {
  if (input.period == null || input.clock == null) return null;
  if (input.period < 1 || input.period > 4) return null;
  const elapsed = elapsedSeconds(
    input.period,
    input.clock,
    NBA_QUARTER_SECONDS,
    "nba",
  );
  if (elapsed == null || elapsed < PACE_AFTER_SECONDS) return null;
  return Math.round((input.scored / elapsed) * REGULATION_SECONDS);
}

const NFL_QUARTER_SECONDS = 15 * 60;
const NFL_REGULATION_SECONDS = 60 * 60;

export function nflPace(input: {
  scored: number;
  period: number | null;
  clock: string | null;
}): number | null {
  if (input.period == null || input.clock == null) return null;
  if (input.period < 1 || input.period > 4) return null;
  const elapsed = elapsedSeconds(
    input.period,
    input.clock,
    NFL_QUARTER_SECONDS,
    "nfl",
  );
  if (elapsed == null || elapsed < PACE_AFTER_SECONDS) return null;
  return Math.round((input.scored / elapsed) * NFL_REGULATION_SECONDS);
}

export function buildLineTracker(input: LineTrackerInput): LineTrackerModel {
  const final = input.status === "final";
  const scoresKnown = input.awayScore != null && input.homeScore != null;
  const margin = scoresKnown ? input.homeScore! - input.awayScore! : null;
  const scored = scoresKnown ? input.homeScore! + input.awayScore! : null;
  const pace =
    scored != null
      ? input.league === "nfl"
        ? nflPace({ scored, period: input.period, clock: input.clock })
        : input.league === "mlb"
          ? null
          : nbaPace({ scored, period: input.period, clock: input.clock })
      : null;

  let spread: SpreadTrack | null = null;
  if (input.lines.homeSpread != null) {
    const cover =
      margin != null ? margin + input.lines.homeSpread : null;
    const right =
      cover == null
        ? null
        : coveringText(cover, input.home, input.away, final);
    const tick = -input.lines.homeSpread;
    const spreadClamp = input.league === "mlb" ? 5 : SPREAD_CLAMP;
    const dot = margin == null ? null : clamp(margin, -spreadClamp, spreadClamp);
    spread = {
      left: formatSpreadLabel(input.home, input.away, input.lines.homeSpread),
      right,
      margin,
      tick,
      dot,
      ariaLabel: right
        ? `${formatSpreadLabel(input.home, input.away, input.lines.homeSpread)}. ${right}.`
        : formatSpreadLabel(input.home, input.away, input.lines.homeSpread),
    };
  }

  let total: TotalTrack | null = null;
  if (input.lines.total != null) {
    const line = input.lines.total;
    const right =
      scored == null
        ? null
        : final
          ? totalFinalText(scored, line)
          : totalLiveText(scored, line, pace);
    const scaleBase = Math.max(scored ?? 0, pace ?? 0, line);
    const scale = scaleBase * 1.1 || 1;
    const remaining =
      scored == null || final || scored > line
        ? null
        : `${Math.floor(line) + 1 - scored} more to go over`;
    total = {
      left: String(line),
      right,
      scored,
      pace: final ? null : pace,
      line,
      scale,
      moreToGo: remaining,
      scoredLabel: scored == null ? null : `${scored} scored`,
      ariaLabel: right ? `${line}. ${right}.` : String(line),
    };
  }

  let money: MoneyTrack | null = null;
  if (input.lines.homeMoney != null && input.lines.awayMoney != null) {
    const favorite = moneyFavorite(
      input.home,
      input.away,
      input.lines.homeMoney,
      input.lines.awayMoney,
    );
    let right: string | null = null;
    if (margin != null) {
      if (margin === 0) right = final ? "Tied" : "Tied";
      else {
        const leader = margin > 0 ? input.home : input.away;
        const by = Math.abs(margin);
        right = final ? `${leader} won by ${by}` : `${leader} ahead by ${by}`;
      }
    }
    money = {
      left: `${favorite.team} ${formatAmericanOdds(favorite.price)}`,
      right,
      underdog: `${favorite.dog} ${formatAmericanOdds(favorite.dogPrice)} to win`,
    };
  }

  return {
    sportsbook: input.lines.sportsbook,
    pace,
    spread,
    total,
    money,
  };
}
