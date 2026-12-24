import { useQuery } from "@tanstack/react-query";
import { fetchNbaPlayerProfile } from "@/shared/lib/api";

export function useNbaPlayerProfile(playerSlug: string | undefined) {
  return useQuery({
    queryKey: ["nba", "player-profile", playerSlug],
    queryFn: () => fetchNbaPlayerProfile(playerSlug!),
    enabled: Boolean(playerSlug),
    retry: false,
  });
}
