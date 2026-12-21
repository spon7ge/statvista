import type { ApiPropBoardRow } from "@/shared/lib/api";
import { rowMatchesBookCounts } from "@/features/props/boardBookCount";

export type NbaPropBoardSide = "over" | "under";
export type TennisPropBoardSide = "win" | "cover" | "over" | "under";
export type NbaHitRateWindow = "l5" | "l10" | "l15";

export type NbaPropBoardFilterSelection = {
  query: string;
  markets?: Set<string>;
  sides?: Set<string>;
  games?: Set<string>;
  /** Exact book counts ("1", "2", …). Empty means every count. */
  bookCounts?: Set<string>;
};

export type NbaPropositionOption = { value: string; label: string };

const LINE_PREFIX = /^(Over|Under)\s+\d+(?:\.\d+)?\s+/i;

const TENNIS_MARKET_LABELS: Record<string, string> = {
  moneyline: "Moneyline",
  games_spread: "Games Spread",
  total_games: "Total Games",
  games_won: "Games Won",
};

export function propositionLabelFromMarket(marketLabel: string, stat: string): string {
  const tennisLabel = TENNIS_MARKET_LABELS[stat];
  if (tennisLabel) return tennisLabel;
  const stripped = marketLabel.replace(LINE_PREFIX, "").trim();
  if (stripped) return stripped;
  return stat.replaceAll("_", " ").replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function collectNbaBoardPropositionOptions(
  rows: ApiPropBoardRow[],
): NbaPropositionOption[] {
  const byStat = new Map<string, string>();
  for (const row of rows) {
    if (!row.stat || byStat.has(row.stat)) continue;
    byStat.set(row.stat, propositionLabelFromMarket(row.market_label, row.stat));
  }
  return [...byStat.entries()]
    .map(([value, label]) => ({ value, label }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

function formatNbaBoardMatchup(row: ApiPropBoardRow): string | null {
  const teamAbbrev = "team_abbrev" in row ? row.team_abbrev : null;
  const homeAway = "home_away" in row ? row.home_away : null;
  if (!teamAbbrev || !row.opponent_abbrev) return null;
  return homeAway === "home"
    ? `${row.opponent_abbrev} @ ${teamAbbrev}`
    : `${teamAbbrev} @ ${row.opponent_abbrev}`;
}

export function collectNbaBoardGameOptions(
  rows: ApiPropBoardRow[],
): NbaPropositionOption[] {
  const byPk = new Map<
    string,
    { label: string; start: string | null }
  >();
  for (const row of rows) {
    const gameId = "game_id" in row ? row.game_id : null;
    if (gameId == null) continue;
    const value = String(gameId);
    if (byPk.has(value)) continue;
    const label = formatNbaBoardMatchup(row);
    if (!label) continue;
    byPk.set(value, { label, start: row.game_start_at });
  }
  return [...byPk.entries()]
    .sort((a, b) => {
      const aStart = a[1].start;
      const bStart = b[1].start;
      if (aStart && bStart && aStart !== bStart) {
        return aStart.localeCompare(bStart);
      }
      if (aStart && !bStart) return -1;
      if (!aStart && bStart) return 1;
      return a[1].label.localeCompare(b[1].label);
    })
    .map(([value, { label }]) => ({ value, label }));
}

/**
 * Filters research-board rows by game, player name, market, side, and
 * how many books post the line. Does not reorder (hit-rate highest→lowest
 * is a sort on the table). The server already anchored the book and
 * matching odds chips.
 */
export function filterNbaPropBoardRows(
  rows: ApiPropBoardRow[],
  {
    query,
    markets,
    sides,
    games,
    bookCounts,
  }: NbaPropBoardFilterSelection,
): ApiPropBoardRow[] {
  const q = query.trim().toLowerCase();
  const marketFilter = markets ?? new Set<string>();
  const sideFilter = sides ?? new Set<string>();
  const gameFilter = games ?? new Set<string>();
  return rows.filter((row) => {
    if (gameFilter.size > 0) {
      const gameId = "game_id" in row ? row.game_id : null;
      if (gameId == null || !gameFilter.has(String(gameId))) {
        return false;
      }
    }
    if (q && !row.player_name.toLowerCase().includes(q)) return false;
    if (marketFilter.size > 0 && !marketFilter.has(row.stat)) return false;
    if (sideFilter.size > 0 && !sideFilter.has(row.side)) return false;
    if (!rowMatchesBookCounts(row, bookCounts)) return false;
    return true;
  });
}
