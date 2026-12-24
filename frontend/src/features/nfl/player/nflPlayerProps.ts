import type { ApiNbaPropBoardRow } from "@/shared/lib/api";
import { playerSlug } from "@/features/nfl/playerSlug";

const STAT_ORDER = [
  "passing_yards",
  "passing_touchdowns",
  "passing_completions",
  "passing_attempts",
  "interceptions",
  "passing_rushing_yards",
  "passing_rushing_touchdowns",
  "longest_completion",
  "touchdowns",
  "rushing_yards",
  "rushing_attempts",
  "rushing_touchdowns",
  "receiving_yards",
  "receiving_touchdowns",
  "receptions",
  "rushing_receiving_yards",
  "longest_reception",
  "longest_rush",
  "kicking_points",
  "field_goals_made",
  "extra_points_made",
  "longest_field_goal",
  "sacks",
  "tackles",
  "tackles_assists",
] as const;

const STAT_LABELS: Record<string, string> = {
  passing_yards: "Pass Yds",
  passing_touchdowns: "Pass TDs",
  passing_completions: "Pass Cmp",
  passing_attempts: "Pass Att",
  interceptions: "INT",
  passing_rushing_yards: "Pass+Rush Yds",
  passing_rushing_touchdowns: "Pass+Rush TDs",
  longest_completion: "Longest Cmp",
  touchdowns: "TDs",
  rushing_yards: "Rush Yds",
  rushing_attempts: "Rush Att",
  rushing_touchdowns: "Rush TDs",
  receiving_yards: "Rec Yds",
  receiving_touchdowns: "Rec TDs",
  receptions: "Rec",
  rushing_receiving_yards: "Rush+Rec Yds",
  longest_reception: "Longest Rec",
  longest_rush: "Longest Rush",
  kicking_points: "Kick Pts",
  field_goals_made: "FG Made",
  extra_points_made: "XP Made",
  longest_field_goal: "Longest FG",
  sacks: "Sacks",
  tackles: "Tackles",
  tackles_assists: "Tkl+Ast",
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
