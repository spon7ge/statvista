import { useQuery } from "@tanstack/react-query";
import { fetchNbaPropBoard } from "@/shared/lib/api";
import type { GameStatus } from "@/features/basketball/lib/types";

export function useBoardForGame(
  espnEventId: string,
  status: GameStatus,
  enabled = true,
) {
  return useQuery({
    queryKey: ["nba", "props", "board", "game", espnEventId],
    queryFn: () => fetchNbaPropBoard("prizepicks", espnEventId),
    enabled: Boolean(espnEventId) && enabled,
    staleTime: 60_000,
    refetchInterval: status === "scheduled" ? 60_000 : false,
  });
}
