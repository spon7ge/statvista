import { queryOptions, useQuery, type QueryClient } from "@tanstack/react-query";
import { fetchTennisPropBoard } from "@/shared/lib/api";

/** Board lines move slowly; keep client cache aligned with the poll. */
export const TENNIS_PROP_BOARD_STALE_MS = 15 * 60_000;

export function tennisPropBoardQueryKey(book: string) {
  return ["tennis", "props", "board", book] as const;
}

export function tennisPropBoardQueryOptions(book = "draftkings") {
  return queryOptions({
    queryKey: tennisPropBoardQueryKey(book),
    queryFn: () => fetchTennisPropBoard(book),
    staleTime: TENNIS_PROP_BOARD_STALE_MS,
    refetchInterval: TENNIS_PROP_BOARD_STALE_MS,
    refetchOnWindowFocus: false,
  });
}

export function useTennisPropBoard(book = "draftkings") {
  return useQuery(tennisPropBoardQueryOptions(book));
}

export function prefetchTennisPropBoard(client: QueryClient) {
  return client.prefetchQuery(tennisPropBoardQueryOptions("draftkings"));
}
