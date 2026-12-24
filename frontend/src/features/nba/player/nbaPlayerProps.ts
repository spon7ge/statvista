import type { ApiNbaPropBoardRow } from "@/shared/lib/api";
import { playerSlug } from "@/features/nba/playerSlug";

const STAT_ORDER = [
  "points",
  "rebounds",
  "assists",
  "threes",
  "pts_rebs",
  "pts_asts",
  "rebs_asts",
  "pts_rebs_asts",
] as const;

const STAT_LABELS: Record<string, string> = {
  points: "Points",
  rebounds: "Rebounds",
  assists: "Assists",
  threes: "3PM",
  pts_rebs: "Pts+Rebs",
  pts_asts: "Pts+Asts",
  rebs_asts: "Rebs+Asts",
  pts_rebs_asts: "Pts+Rebs+Asts",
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
  row: ApiNbaPropBoardRow,
  player: { name: string; slug: string },
): boolean {
  if (playerSlug(row.player_name) === player.slug) return true;
  if (row.player_key && playerSlug(row.player_key) === player.slug) return true;
  return row.player_name.trim().toLowerCase() === player.name.trim().toLowerCase();
}

function sideOdds(row: ApiNbaPropBoardRow, side: "over" | "under"): number | null {
  const fromAnchor =
    side === "over" ? row.anchor.over_american : row.anchor.under_american;
  if (fromAnchor != null) return fromAnchor;
  return row.side === side ? row.anchor.american : null;
}

export function groupPlayerPropLines(
  rows: ApiNbaPropBoardRow[],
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
        avg: row.season_avg,
      });
      continue;
    }
    if (existing.overAmerican == null && overAmerican != null) {
      existing.overAmerican = overAmerican;
    }
    if (existing.underAmerican == null && underAmerican != null) {
      existing.underAmerican = underAmerican;
    }
    if (existing.avg == null && row.season_avg != null) {
      existing.avg = row.season_avg;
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
