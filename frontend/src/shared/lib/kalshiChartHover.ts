export type KalshiChartGeometry = {
  width: number;
  padLeft: number;
  padRight: number;
};

export function nearestKalshiPointIndex(
  clientX: number,
  rect: { left: number; width: number },
  points: ReadonlyArray<{ ts: number }>,
  geometry: KalshiChartGeometry,
): number {
  if (points.length <= 1) return 0;
  const plotWidth = geometry.width - geometry.padLeft - geometry.padRight;
  const plotLeft = rect.left + (geometry.padLeft / geometry.width) * rect.width;
  const plotPx = (plotWidth / geometry.width) * rect.width;
  const ratio = Math.min(Math.max((clientX - plotLeft) / plotPx, 0), 1);
  const minTs = points[0]!.ts;
  const maxTs = points[points.length - 1]!.ts;
  if (maxTs <= minTs) return points.length - 1;
  const ts = minTs + ratio * (maxTs - minTs);
  let best = 0;
  let bestDist = Infinity;
  for (let i = 0; i < points.length; i++) {
    const dist = Math.abs(points[i]!.ts - ts);
    if (dist < bestDist) {
      bestDist = dist;
      best = i;
    }
  }
  return best;
}

export function formatKalshiChartStatus({
  inspecting,
  ts,
  clock,
  liveChart,
}: {
  inspecting: boolean;
  ts: number;
  clock?: string | null;
  liveChart: boolean;
}): string {
  if (liveChart && clock) return clock;
  if (inspecting) return formatKalshiHoverTime(ts);
  return "Now";
}

export function formatKalshiHoverTime(ts: number, now = new Date()): string {
  const date = new Date(ts * 1000);
  const time = date.toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
  });
  const sameDay =
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate();
  if (sameDay) return time;
  const day = date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });
  return `${day}, ${time}`;
}
