import { queryOptions, useQuery, type QueryClient } from "@tanstack/react-query";
import { fetchNflPropBoard } from "@/shared/lib/api";

/** Board lines move slowly; keep client cache aligned with the poll. */
export const NFL_PROP_BOARD_STALE_MS = 15 * 60_000;

export function nflPropBoardQueryKey(book: string) {
  return ["nfl", "props", "board", book] as const;
}

export function nflPropBoardQueryOptions(book = "prizepicks") {
  return queryOptions({
    queryKey: nflPropBoardQueryKey(book),
    queryFn: () => fetchNflPropBoard(book),
    staleTime: NFL_PROP_BOARD_STALE_MS,
    refetchInterval: NFL_PROP_BOARD_STALE_MS,
    refetchOnWindowFocus: false,
  });
}

export function useNflPropBoard(book = "prizepicks") {
  return useQuery(nflPropBoardQueryOptions(book));
}

export function prefetchNflPropBoard(client: QueryClient) {
  return client.prefetchQuery(nflPropBoardQueryOptions("prizepicks"));
}
