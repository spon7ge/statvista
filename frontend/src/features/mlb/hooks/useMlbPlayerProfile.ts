import { useQuery } from "@tanstack/react-query";
import { fetchMlbPlayerProfile } from "@/shared/lib/api";

export function useMlbPlayerProfile(playerSlug: string | undefined) {
  return useQuery({
    queryKey: ["mlb", "player-profile", playerSlug],
    queryFn: () => fetchMlbPlayerProfile(playerSlug!),
    enabled: Boolean(playerSlug),
    retry: false,
  });
}
