export type SplitGame = {
  pts: number | null;
  min: number | null;
  home_away: "home" | "away" | null;
  opp: string | null;
};

export type Split = { avg: number | null; hits: number; n: number };

export function splitOf(
  games: SplitGame[],
  line: number | null,
  side: "over" | "under",
): Split {
  const values = games
    .map((game) => game.pts)
    .filter((value): value is number => value != null);
  if (values.length === 0 || line == null) {
    const avg = values.length
      ? Math.round((values.reduce((sum, value) => sum + value, 0) / values.length) * 10) / 10
      : null;
    return { avg, hits: 0, n: values.length };
  }
  const hits = values.filter((value) => (side === "under" ? value < line : value > line)).length;
  const avg = Math.round((values.reduce((sum, value) => sum + value, 0) / values.length) * 10) / 10;
  return { avg, hits, n: values.length };
}
