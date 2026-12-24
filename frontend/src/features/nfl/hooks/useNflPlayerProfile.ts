import { useQuery } from "@tanstack/react-query";
import { fetchNflPlayerProfile } from "@/shared/lib/api";

export function useNflPlayerProfile(playerSlug: string | undefined) {
  return useQuery({
    queryKey: ["nfl", "player-profile", playerSlug],
    queryFn: () => fetchNflPlayerProfile(playerSlug!),
    enabled: Boolean(playerSlug),
    retry: false,
  });
}
