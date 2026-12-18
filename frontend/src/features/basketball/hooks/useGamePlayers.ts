import { useQuery } from "@tanstack/react-query";
import type { GamePlayers } from "../game/stats/gamePlayers";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export function useGamePlayers(espnEventId: string, enabled = true) {
  return useQuery({
    queryKey: ["nba", "game-players", espnEventId],
    queryFn: async (): Promise<GamePlayers> => {
      const res = await fetch(
        `${API_BASE}/api/nba/games/${encodeURIComponent(espnEventId)}/players`,
        { headers: { Accept: "application/json" } },
      );
      if (!res.ok) {
        throw new Error(`NBA players request failed: ${res.status}`);
      }
      return res.json();
    },
    enabled: Boolean(espnEventId) && enabled,
    staleTime: 5 * 60_000,
  });
}
