import { useQuery } from "@tanstack/react-query";
import type { ClosingOutcome } from "@/features/basketball/game/stats/closingLines";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export function useClosingLines(date: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ["nba", "closing", date],
    enabled: Boolean(date) && enabled,
    staleTime: 10 * 60_000,
    queryFn: async (): Promise<ClosingOutcome[]> => {
      const response = await fetch(
        `${API_BASE}/api/nba/quotes/closing?date=${encodeURIComponent(date ?? "")}`,
      );
      if (!response.ok) throw new Error("closing lines unavailable");
      const body = (await response.json()) as { outcomes?: ClosingOutcome[] };
      return body.outcomes ?? [];
    },
  });
}
