import { useQuery } from "@tanstack/react-query";
import { fetchNflScoreboardDates } from "@/shared/lib/api";

export function useNflGameDates() {
  const query = useQuery({
    queryKey: ["nfl", "scoreboard", "dates"],
    queryFn: fetchNflScoreboardDates,
  });
  return {
    ...query,
    dates: query.data?.dates ?? [],
    hasNeverLoaded: query.isError && query.data === undefined,
  };
}
