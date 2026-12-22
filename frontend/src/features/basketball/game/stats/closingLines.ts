export type ClosingPrice = {
  line: number | null;
  price_american?: number | null;
};

export type ClosingOutcome = {
  book: string;
  market_raw: string;
  subject_name: string | null;
  side: string;
  open: ClosingPrice | null;
  closing: (ClosingPrice & { quote_key?: string }) | null;
};

const STATS = [
  { market: "player_points", label: "PTS", column: "PTS" },
  { market: "player_rebounds", label: "REB", column: "REB" },
  { market: "player_assists", label: "AST", column: "AST" },
  { market: "player_threes", label: "3PM", column: "3P" },
] as const;

export function closeMark(
  stat: number | null,
  line: number | null,
  final: boolean,
): "✓" | "✗" | "push" | "" {
  if (line == null || !final || stat == null) return "";
  if (stat === line) return "push";
  return stat > line ? "✓" : "✗";
}

export function sideResult(
  stat: number | null,
  line: number | null,
  side: "over" | "under",
): "hit" | "miss" | "push" | null {
  if (stat == null || line == null) return null;
  if (stat === line) return "push";
  const over = stat > line;
  if (side === "over") return over ? "hit" : "miss";
  return over ? "miss" : "hit";
}

export function lineMove(open: number | null, close: number | null): string {
  if (open == null || close == null) return "—";
  const arrow = close > open ? " ▲" : close < open ? " ▼" : "";
  return `${open} → ${close}${arrow}`;
}

export function boxStatLine(
  label: string,
  stat: number | null,
  line: number | null,
  final: boolean,
): string {
  const mark = closeMark(stat, line, final);
  const value = stat == null ? "—" : String(stat);
  const number = line == null ? "—" : String(line);
  return mark ? `${label} ${value} / ${number} ${mark}` : `${label} ${value} / ${number}`;
}

function sameName(left: string | null | undefined, right: string): boolean {
  return (left ?? "").trim().toLowerCase() === right.trim().toLowerCase();
}

export function closingLineFor(
  outcomes: ClosingOutcome[],
  name: string,
  market: string,
): number | null {
  const rows = outcomes.filter(
    (row) =>
      row.book === "prizepicks" &&
      row.market_raw === market &&
      sameName(row.subject_name, name) &&
      row.closing?.line != null,
  );
  const chosen = rows.find((row) => row.side === "over") ?? rows[0];
  return chosen?.closing?.line ?? null;
}

export function statValue(columns: string[], values: string[], column: string): number | null {
  const aliases = column === "3P" ? ["3P", "3PT"] : [column];
  const index = aliases.map((name) => columns.indexOf(name)).find((item) => item >= 0) ?? -1;
  if (index < 0) return null;
  const raw = values[index] ?? "";
  const match = raw.match(/-?\d+(\.\d+)?/);
  if (!match) return null;
  return Number(match[0]);
}

export function playerStat(
  columns: string[],
  values: string[],
  market: string,
): number | null {
  const stat = STATS.find((item) => item.market === market);
  if (!stat) return null;
  return statValue(columns, values, stat.column);
}

export function boxCloseText(
  name: string,
  columns: string[],
  values: string[],
  outcomes: ClosingOutcome[],
  final: boolean,
): string {
  return STATS.map((stat) =>
    boxStatLine(
      stat.label,
      statValue(columns, values, stat.column),
      closingLineFor(outcomes, name, stat.market),
      final,
    ),
  ).join("  ");
}
