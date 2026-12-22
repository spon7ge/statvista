import type { ApiNflOddsResponse, ApiWnbaOddsGame } from "@/shared/lib/api";
import {
  collectNbaOddsBookBoards,
  type NbaOddsBookBoardView,
} from "@/features/basketball/lib/nbaOddsBoard";

const ABBREV_ALIASES: Record<string, string> = {
  JAC: "JAX",
  LA: "LAR",
  WAS: "WSH",
};

function canonicalAbbrev(abbrev: string): string {
  const upper = abbrev.trim().toUpperCase();
  return ABBREV_ALIASES[upper] ?? upper;
}

export function collectNflOddsBookBoards(
  response: ApiNflOddsResponse | null | undefined,
  awayAbbrev: string,
  homeAbbrev: string,
): NbaOddsBookBoardView[] {
  if (!response) return [];
  const normalized: ApiNflOddsResponse = {
    ...response,
    games: (response.games ?? []).map(normalizeGame),
    book_boards: (response.book_boards ?? []).map(normalizeGame),
  };
  return collectNbaOddsBookBoards(
    normalized,
    canonicalAbbrev(awayAbbrev),
    canonicalAbbrev(homeAbbrev),
  );
}

function normalizeGame(game: ApiWnbaOddsGame): ApiWnbaOddsGame {
  return {
    ...game,
    away_abbrev: canonicalAbbrev(game.away_abbrev),
    home_abbrev: canonicalAbbrev(game.home_abbrev),
    spread_team_abbrev: game.spread_team_abbrev
      ? canonicalAbbrev(game.spread_team_abbrev)
      : game.spread_team_abbrev,
  };
}
