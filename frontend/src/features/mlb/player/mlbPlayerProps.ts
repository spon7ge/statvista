import type { ApiMlbPropBoardRow } from "@/shared/lib/api";
import { playerSlug } from "@/features/mlb/playerSlug";

const STAT_ORDER = [
  "hits",
  "home_runs",
  "rbis",
  "runs",
  "total_bases",
  "stolen_bases",
  "walks",
  "batter_strikeouts",
  "pitcher_strikeouts",
  "hits_allowed",
  "earned_runs_allowed",
  "walks_allowed",
  "pitching_outs",
] as const;

const STAT_LABELS: Record<string, string> = {
  hits: "Hits",
  home_runs: "Home Runs",
  rbis: "RBIs",
  runs: "Runs",
  total_bases: "Total Bases",
  stolen_bases: "Stolen Bases",
  walks: "Walks",
  batter_strikeouts: "Batter Strikeouts",
  pitcher_strikeouts: "Pitcher Strikeouts",
  hits_allowed: "Hits Allowed",
  earned_runs_allowed: "Earned Runs",
  walks_allowed: "Walks Allowed",
  pitching_outs: "Pitching Outs",
};

export type PlayerPropLine = {
  stat: string;
  label: string;
  line: number;
  overAmerican: number | null;
  underAmerican: number | null;
  avg: number | null;
};

function matchesPlayer(
  row: ApiMlbPropBoardRow,
  player: { name: string; slug: string },
): boolean {
  if (playerSlug(row.player_name) === player.slug) return true;
  return row.player_name.trim().toLowerCase() === player.name.trim().toLowerCase();
}

function sideOdds(row: ApiMlbPropBoardRow, side: "over" | "under"): number | null {
  const fromAnchor =
    side === "over" ? row.anchor.over_american : row.anchor.under_american;
  if (fromAnchor != null) return fromAnchor;
  return row.side === side ? row.anchor.american : null;
}

export function groupPlayerPropLines(
  rows: ApiMlbPropBoardRow[],
  player: { name: string; slug: string },
): PlayerPropLine[] {
  const byStat = new Map<string, PlayerPropLine>();
  for (const row of rows) {
    if (!matchesPlayer(row, player)) continue;
    const overAmerican = sideOdds(row, "over");
    const underAmerican = sideOdds(row, "under");
    const existing = byStat.get(row.stat);
    if (!existing) {
      byStat.set(row.stat, {
        stat: row.stat,
        label: STAT_LABELS[row.stat] ?? row.stat.replace(/_/g, " "),
        line: row.line,
        overAmerican,
        underAmerican,
        avg: null,
      });
      continue;
    }
    if (existing.overAmerican == null && overAmerican != null) {
      existing.overAmerican = overAmerican;
    }
    if (existing.underAmerican == null && underAmerican != null) {
      existing.underAmerican = underAmerican;
    }
  }
  return [...byStat.values()].sort((a, b) => {
    const ai = STAT_ORDER.indexOf(a.stat as (typeof STAT_ORDER)[number]);
    const bi = STAT_ORDER.indexOf(b.stat as (typeof STAT_ORDER)[number]);
    if (ai === -1 && bi === -1) return a.label.localeCompare(b.label);
    if (ai === -1) return 1;
    if (bi === -1) return -1;
    return ai - bi;
  });
}
