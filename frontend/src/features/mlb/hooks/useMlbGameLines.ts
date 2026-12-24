import { useEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchMlbGameLines } from "@/shared/lib/api";
import { easternDateFromKickoff } from "@/features/basketball/lib/nbaLineTracker";
import type { MlbGameDetailView } from "../lib/types";

const REFETCH_MS = 60_000;

function shouldPoll(status: MlbGameDetailView["status"]): boolean {
  return status === "scheduled" || status === "live" || status === "halftime";
}

export function useMlbGameLines(
  detail: Pick<MlbGameDetailView, "startTime" | "status" | "away" | "home">,
) {
  const date = easternDateFromKickoff(detail.startTime);
  const query = useQuery({
    queryKey: ["mlb", "odds", "lines", date, detail.away.abbrev, detail.home.abbrev],
    queryFn: () =>
      fetchMlbGameLines({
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
