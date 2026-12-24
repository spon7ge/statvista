import { useEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchNbaGameLines } from "@/shared/lib/api";
import { easternDateFromKickoff } from "../lib/nbaLineTracker";
import type { GameDetail } from "../lib/types";

const REFETCH_MS = 60_000;

function shouldPoll(status: GameDetail["status"]): boolean {
  return status === "scheduled" || status === "live" || status === "halftime";
}

export function useNbaGameLines(
  detail: Pick<GameDetail, "kickoff" | "status" | "away" | "home">,
) {
  const date = easternDateFromKickoff(detail.kickoff);
  const query = useQuery({
    queryKey: ["nba", "odds", "lines", date, detail.away.abbrev, detail.home.abbrev],
    queryFn: () =>
      fetchNbaGameLines({
        date: date!,
        away: detail.away.abbrev,
        home: detail.home.abbrev,
      }),
    enabled: Boolean(date),
    refetchInterval: shouldPoll(detail.status) ? REFETCH_MS : false,
  });

  const previousStatus = useRef(detail.status);
  useEffect(() => {
    const wasScheduled = previousStatus.current === "scheduled";
    previousStatus.current = detail.status;
    if (
      wasScheduled &&
      (detail.status === "live" || detail.status === "halftime")
    ) {
      void query.refetch();
    }
  }, [detail.status, query]);

  return query;
}
