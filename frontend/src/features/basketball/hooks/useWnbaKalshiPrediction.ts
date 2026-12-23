import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchWnbaKalshiPrediction } from "@/shared/lib/api";

const REFETCH_MS = 60_000;
/** Browser timers above this clamp or overflow, so far-out kickoffs must be chained. */
const MAX_TIMEOUT_MS = 2_147_483_647;

function beforeKickoff(
  kickoff: string | null | undefined,
  nowMs: number,
): boolean {
  if (!kickoff) return false;
  const kickoffMs = Date.parse(kickoff);
  return Number.isFinite(kickoffMs) && nowMs < kickoffMs;
}

export function useWnbaKalshiPrediction({
  espnEventId,
  kickoff,
  enabled = true,
}: {
  espnEventId: string;
  kickoff: string | null | undefined;
  enabled?: boolean;
}) {
  const [visible, setVisible] = useState(
    () =>
      typeof document === "undefined" || document.visibilityState === "visible",
  );
  const [, setKickoffTick] = useState(0);

  useEffect(() => {
    const onVisibility = () => {
      setVisible(document.visibilityState === "visible");
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, []);

  useEffect(() => {
    if (!kickoff) return;
    const kickoffMs = Date.parse(kickoff);
    if (!Number.isFinite(kickoffMs)) return;

    let timer: number | undefined;
    const schedule = () => {
      const remaining = kickoffMs - Date.now();
      if (remaining <= 0) {
        setKickoffTick((tick) => tick + 1);
        return;
      }
      timer = window.setTimeout(schedule, Math.min(remaining, MAX_TIMEOUT_MS));
    };
    schedule();
    return () => {
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [kickoff]);

  return useQuery({
    queryKey: ["wnba", "kalshi-prediction", espnEventId],
    queryFn: () => fetchWnbaKalshiPrediction(espnEventId),
    enabled: Boolean(espnEventId) && enabled,
    refetchInterval: () =>
      Boolean(enabled) && visible && beforeKickoff(kickoff, Date.now())
        ? REFETCH_MS
        : false,
    refetchIntervalInBackground: false,
  });
}
