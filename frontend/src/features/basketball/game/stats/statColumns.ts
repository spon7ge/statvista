export type StatGroup = "averages" | "form" | "advanced";

export const AVERAGE_COLUMNS = [
  { key: "pos", label: "POS" },
  { key: "gp", label: "GP" },
  { key: "min", label: "MIN" },
  { key: "pts", label: "PTS" },
  { key: "reb", label: "REB" },
  { key: "ast", label: "AST" },
  { key: "stl", label: "STL" },
  { key: "blk", label: "BLK" },
  { key: "tov", label: "TO" },
  { key: "fgPct", label: "FG%" },
  { key: "fg3m", label: "3PM" },
  { key: "fg3Pct", label: "3P%" },
  { key: "ftPct", label: "FT%" },
] as const;

export const FORM_COLUMNS = [
  { key: "min", label: "MIN" },
  { key: "pts", label: "PTS" },
  { key: "reb", label: "REB" },
  { key: "ast", label: "AST" },
  { key: "fg3m", label: "3PM" },
  { key: "pra", label: "PRA" },
] as const;

export const ADVANCED_COLUMNS = [
  { key: "usgPct", label: "USG%" },
  { key: "efgPct", label: "EFG%" },
  { key: "tsPct", label: "TS%" },
  { key: "astPct", label: "AST%" },
  { key: "astTo", label: "AST/TO" },
  { key: "orebPct", label: "OREB%" },
  { key: "drebPct", label: "DREB%" },
  { key: "rebPct", label: "REB%" },
  { key: "tovPct", label: "TOV%" },
  { key: "offRtg", label: "OFF" },
  { key: "defRtg", label: "DEF" },
  { key: "netRtg", label: "NET" },
  { key: "pie", label: "PIE" },
] as const;

/** ▲ when the recent window is at least 10% above the season line, ▼ when below. */
export function formMark(
  recent: number | null | undefined,
  season: number | null | undefined,
): "up" | "down" | null {
  if (recent == null || season == null || season === 0) return null;
  const delta = (recent - season) / Math.abs(season);
  if (delta >= 0.1) return "up";
  if (delta <= -0.1) return "down";
  return null;
}
