import { useQuery } from "@tanstack/react-query";
import { fetchNflOdds } from "@/shared/lib/api";

const REFETCH_MS = 60_000;

export function useNflOdds() {
  return useQuery({
    queryKey: ["nfl", "odds", "today"],
    queryFn: fetchNflOdds,
    refetchInterval: REFETCH_MS,
  });
}
