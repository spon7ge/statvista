import { statValue } from "./stats/closingLines";
import type { GameDetail, GameDetailBoxScorePlayer } from "../lib/types";

export type TopPerformerKey = "pts" | "reb" | "ast";

export type TopPerformerCard = {
  key: TopPerformerKey;
  label: "Points" | "Rebounds" | "Assists";
  value: string;
  lastName: string;
  fullName: string;
  side: "away" | "home";
  headshotUrl: string | null;
};

const STATS: { key: TopPerformerKey; label: TopPerformerCard["label"]; column: string }[] = [
  { key: "pts", label: "Points", column: "PTS" },
  { key: "reb", label: "Rebounds", column: "REB" },
  { key: "ast", label: "Assists", column: "AST" },
];

type SidePlayer = GameDetailBoxScorePlayer & { side: "away" | "home" };

function lastName(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return parts[parts.length - 1] ?? name;
}

function headshotUrl(league: GameDetail["league"], athleteId: string | null | undefined): string | null {
  const id = athleteId?.trim();
  if (!id) return null;
  return `https://a.espncdn.com/i/headshots/${league}/players/full/${id}.png`;
}

/** Leaders in points, rebounds, and assists from the current game's box score. */
export function selectTopPerformers(detail: GameDetail): TopPerformerCard[] {
  const box = detail.boxScore;
  if (!box) return [];

  const players: SidePlayer[] = [
    ...box.away.map((player) => ({ ...player, side: "away" as const })),
    ...box.home.map((player) => ({ ...player, side: "home" as const })),
  ].filter((player) => !player.didNotPlay);

  const cards: TopPerformerCard[] = [];
  for (const stat of STATS) {
    if (!box.columns.includes(stat.column)) continue;

    let best: { player: SidePlayer; value: number } | null = null;
    for (const player of players) {
      const value = statValue(box.columns, player.values, stat.column);
      if (value == null) continue;
      if (!best || value > best.value) best = { player, value };
    }
    if (!best) continue;

    cards.push({
      key: stat.key,
      label: stat.label,
      value: String(best.value),
      lastName: lastName(best.player.name),
      fullName: best.player.name,
      side: best.player.side,
      headshotUrl: headshotUrl(detail.league, best.player.espnAthleteId),
    });
  }
  return cards;
}
