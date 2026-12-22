import { useQuery } from "@tanstack/react-query";
import {
  fetchNflTeamPreview,
  type NflTeamPreviewParams,
} from "@/shared/lib/api";

const REFETCH_MS = 15 * 60_000;

export function useNflTeamPreview({
  espnEventId,
  side,
  enabled = true,
}: NflTeamPreviewParams & { enabled?: boolean }) {
  return useQuery({
    queryKey: ["nfl", "team-preview", espnEventId, side],
    queryFn: () => fetchNflTeamPreview({ espnEventId, side }),
    enabled: Boolean(espnEventId) && enabled,
    refetchInterval: REFETCH_MS,
  });
}
