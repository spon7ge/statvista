import type { GameStatus, HomeLeague } from "./types";

export function gameDetailHref(game: {
  league: HomeLeague;
  espnEventId?: string | null;
  mlbGamePk?: string | null;
  status?: GameStatus;
}): string | null {
  if (game.league === "mlb" && game.mlbGamePk) {
    return `/mlb/games/${game.mlbGamePk}`;
  }
  if (game.league === "nba" && game.espnEventId) {
    return `/nba/games/${game.espnEventId}`;
  }
  if (game.league === "nfl") {
    if (
      game.espnEventId &&
      (game.status === "live" ||
        game.status === "halftime" ||
        game.status === "scheduled" ||
        game.status === "final")
    ) {
      return `/nfl/games/${game.espnEventId}`;
    }
    return null;
  }
  if (game.league !== "nba" && game.espnEventId) {
    return `/games/${game.espnEventId}`;
  }
  return null;
}
