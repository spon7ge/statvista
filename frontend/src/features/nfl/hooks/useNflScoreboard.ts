import { useQuery } from "@tanstack/react-query";
import { slateEtDate } from "@/shared/lib/matchupSlateDate";
import {
  fetchNflScoreboard,
  fetchNflScoreboardByDate,
} from "@/shared/lib/api";
import { shouldPollScoreboard } from "@/shared/lib/mapScoreboard";

const REFETCH_MS = 18_000;

export function useNflScoreboard(
  dateEt?: string,
  options?: { enabled?: boolean },
) {
  const today = slateEtDate();
  const selected = dateEt ?? today;
  const isToday = selected === today;
  const enabled = options?.enabled ?? true;

  const query = useQuery({
    queryKey: isToday
      ? ["nfl", "scoreboard", "today"]
      : ["nfl", "scoreboard", selected],
    queryFn: () =>
      isToday ? fetchNflScoreboard() : fetchNflScoreboardByDate(selected),
    enabled,
    refetchInterval: (q) =>
      isToday && shouldPollScoreboard(q.state.data?.games)
        ? REFETCH_MS
        : false,
  });

  const games = query.data?.games ?? [];
  return {
    ...query,
    games,
    shouldPoll: isToday && shouldPollScoreboard(query.data?.games),
    hasNeverLoaded: query.isError && query.data === undefined,
  };
}
