import { useEffect, useRef, useState, type MouseEvent } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { useMlbKalshiPrediction } from "@/features/mlb/hooks/useMlbKalshiPrediction";
import type { ApiMlbKalshiPrediction } from "@/shared/lib/api";
import {
  formatKalshiChartStatus,
  nearestKalshiPointIndex,
} from "@/shared/lib/kalshiChartHover";
import kalshiLogo from "@/assets/kalshi-logo.svg";
import { MLB_BOARD } from "./mlbGameLayout";
import type { MlbGameDetailTeam, MlbGameDetailView } from "../lib/types";

function predictionSeriesStatus(status: MlbGameDetailView["status"]): string {
  return status === "halftime" ? "live" : status;
}

const CHART = {
  width: 640,
  height: 300,
  padLeft: 78,
  padRight: 10,
  padTop: 16,
  padBottom: 44,
} as const;

const PLOT_WIDTH = CHART.width - CHART.padLeft - CHART.padRight;
const PLOT_HEIGHT = CHART.height - CHART.padTop - CHART.padBottom;
const WINDOW_SECONDS = 3 * 24 * 60 * 60;
const GRID = "rgba(243,235,218,0.16)";
const CHART_LABEL_PX = 12.5;

function svgLabelSize(svg: SVGSVGElement | null): number {
  if (!svg) return CHART_LABEL_PX;
  const rect = svg.getBoundingClientRect();
  const scale = Math.min(rect.width / CHART.width, rect.height / CHART.height);
  if (!(scale > 0)) return CHART_LABEL_PX;
  return CHART_LABEL_PX / scale;
}

type TimelinePoint = ApiMlbKalshiPrediction["timeline"][number];

function wholePct(value: number): number {
  return Math.round(value);
}

function formatLinesAsOf(asOf: string, now = new Date()): string | null {
  const date = new Date(asOf);
  if (Number.isNaN(date.getTime())) return null;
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

export function lastThreeDays(points: TimelinePoint[]): TimelinePoint[] {
  if (points.length === 0) return points;
  const end = points[points.length - 1]!.ts;
  const start = end - WINDOW_SECONDS;
  if (points[0]!.ts >= start) return points;
  let carry = points[0]!;
  for (const point of points) {
    if (point.ts <= start) carry = point;
    else break;
  }
  const kept = points.filter((point) => point.ts >= start);
  if (kept.length === 0 || kept[0]!.ts > start) {
    return [{ ...carry, ts: start }, ...kept];
  }
  return kept;
}

function yTicks(points: TimelinePoint[]): number[] {
  let min = 100;
  let max = 0;
  for (const point of points) {
    min = Math.min(min, point.away_win_pct, point.home_win_pct);
    max = Math.max(max, point.away_win_pct, point.home_win_pct);
  }
  const span = max - min;
  const step = span >= 30 ? 15 : span >= 15 ? 10 : 5;
  const lo = Math.max(0, 50 - Math.ceil((50 - min) / step) * step);
  const hi = Math.min(100, 50 + Math.ceil((max - 50) / step) * step);
  const ticks: number[] = [];
  for (let tick = hi; tick >= lo; tick -= step) ticks.push(tick);
  return ticks.length > 0 ? ticks : [50];
}

function xForTs(ts: number, minTs: number, maxTs: number): number {
  if (maxTs <= minTs) return CHART.padLeft + PLOT_WIDTH;
  return CHART.padLeft + ((ts - minTs) / (maxTs - minTs)) * PLOT_WIDTH;
}

function yForPct(pct: number, min: number, max: number): number {
  if (max <= min) return CHART.padTop + PLOT_HEIGHT / 2;
  return CHART.padTop + (1 - (pct - min) / (max - min)) * PLOT_HEIGHT;
}

function linePoints(
  points: TimelinePoint[],
  side: "away_win_pct" | "home_win_pct",
  minTs: number,
  maxTs: number,
  yMin: number,
  yMax: number,
): string {
  return points
    .map((point) => {
      const x = xForTs(point.ts, minTs, maxTs);
      const y = yForPct(point[side], yMin, yMax);
      return `${x},${y}`;
    })
    .join(" ");
}

function periodLabels(
  markers: Array<{ label: string; start_ts: number }>,
  minTs: number,
  maxTs: number,
): Array<{ key: string; x: number; label: string }> {
  const plotLeft = CHART.padLeft;
  const plotRight = CHART.padLeft + PLOT_WIDTH;
  return markers
    .filter((marker) => marker.start_ts <= maxTs)
    .map((marker) => ({
      key: marker.label,
      x: Math.min(plotRight, Math.max(plotLeft, xForTs(marker.start_ts, minTs, maxTs))),
      label: marker.label,
    }));
}

function dateLabels(
  points: TimelinePoint[],
  minTs: number,
  maxTs: number,
): Array<{ key: string; x: number; label: string }> {
  const seen = new Set<string>();
  const labels: Array<{ key: string; x: number; label: string }> = [];
  const minX = CHART.padLeft + 28;
  const maxX = CHART.padLeft + PLOT_WIDTH - 28;
  for (const point of points) {
    const date = new Date(point.ts * 1000);
    const key = `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const x = Math.min(maxX, Math.max(minX, xForTs(point.ts, minTs, maxTs)));
    const previous = labels[labels.length - 1];
    if (previous && x - previous.x < 72) continue;
    labels.push({
      key,
      x,
      label: date.toLocaleDateString("en-US", { month: "short", day: "numeric" }),
    });
  }
  return labels;
}

function TeamMark({
  team,
  testId,
}: {
  team: MlbGameDetailTeam;
  testId: string;
}) {
  if (team.logoUrl) {
    return (
      <img
        data-testid={testId}
        src={team.logoUrl}
        alt={team.name}
        className="size-10 object-contain"
      />
    );
  }
  return (
    <span
      data-testid={testId}
      className="flex size-10 items-center justify-center text-[11px] font-bold tracking-wide text-c3"
    >
      {team.abbrev}
    </span>
  );
}

function PoweredByKalshi() {
  return (
    <p className="mt-1 flex items-center gap-1.5 text-xs text-c3">
      Powered by
      <img src={kalshiLogo} alt="Kalshi" className="h-[13px] w-auto" />
    </p>
  );
}

function Header({ asOf }: { asOf: string | null }) {
  const formatted = asOf ? formatLinesAsOf(asOf) : null;
  return (
    <div className="mb-2 flex items-baseline justify-between gap-3">
      <h2 className="text-[22px] font-semibold text-c3">Predictions</h2>
      {formatted ? (
        <p className="text-right text-sm text-muted">Lines as of {formatted}</p>
      ) : null}
    </div>
  );
}

export function MlbKalshiPrediction({ detail }: { detail: MlbGameDetailView }) {
  const query = useMlbKalshiPrediction({
    mlbGamePk: detail.mlbGamePk,
    kickoff: detail.startTime,
    status: detail.status,
    enabled: true,
  });
  const lastGoodRef = useRef<ApiMlbKalshiPrediction | null>(null);
  const lastGoodStatusRef = useRef(predictionSeriesStatus(detail.status));
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [chartLabelSize, setChartLabelSize] = useState(CHART_LABEL_PX);
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  if (
    lastGoodRef.current?.mlb_game_pk !== detail.mlbGamePk ||
    lastGoodStatusRef.current !== predictionSeriesStatus(detail.status)
  ) {
    lastGoodRef.current = null;
    lastGoodStatusRef.current = predictionSeriesStatus(detail.status);
  }
  const incoming =
    query.data?.mlb_game_pk === detail.mlbGamePk ? query.data : undefined;
  if (incoming && (incoming.timeline?.length ?? 0) > 0) {
    lastGoodRef.current = incoming;
  }
  const prediction =
    incoming && (incoming.timeline?.length ?? 0) > 0
      ? incoming
      : (lastGoodRef.current ?? incoming);
  const liveChart = detail.status !== "scheduled";
  const timeline = liveChart
    ? (prediction?.timeline ?? [])
    : lastThreeDays(prediction?.timeline ?? []);
  const hasChart = timeline.length > 0;
  const lastGoodAsOf = hasChart ? (prediction?.as_of ?? null) : null;
  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;
    const update = () => setChartLabelSize(svgLabelSize(svg));
    update();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(update);
    observer.observe(svg);
    return () => observer.disconnect();
  }, [hasChart]);
  useEffect(() => {
    setHoverIndex(null);
  }, [detail.mlbGamePk, detail.status]);

  if ((query.isPending || query.isFetching) && !prediction) {
    return (
      <GameSection data-testid="mlb-kalshi-prediction" className={MLB_BOARD}>
        <Header asOf={null} />
        <p className="text-[18px] text-c3">Loading predictions</p>
      </GameSection>
    );
  }

  if (!hasChart) {
    return (
      <GameSection data-testid="mlb-kalshi-prediction" className={MLB_BOARD}>
        <Header asOf={null} />
        <p className="text-[18px] text-c3">Predictions unavailable</p>
        <PoweredByKalshi />
      </GameSection>
    );
  }

  const awayColor = detail.away.color;
  const homeColor = detail.home.color;
  const timestamps = timeline.map((point) => point.ts);
  const minTs = Math.min(...timestamps);
  const maxTs = Math.max(...timestamps);
  const ticks = yTicks(timeline);
  const yMax = ticks[0]!;
  const yMin = ticks[ticks.length - 1]!;
  const labels = liveChart
    ? periodLabels(prediction?.period_markers ?? [], minTs, maxTs)
    : dateLabels(timeline, minTs, maxTs);
  const inspecting = hoverIndex != null;
  const activeIndex = inspecting
    ? Math.min(Math.max(hoverIndex, 0), timeline.length - 1)
    : timeline.length - 1;
  const active = timeline[activeIndex]!;
  const awayPct = wholePct(
    inspecting
      ? active.away_win_pct
      : (prediction?.away_win_pct ?? active.away_win_pct),
  );
  const homePct = wholePct(
    inspecting
      ? active.home_win_pct
      : (prediction?.home_win_pct ?? active.home_win_pct),
  );
  const activeX = xForTs(active.ts, minTs, maxTs);
  const statusLabel = formatKalshiChartStatus({
    inspecting,
    ts: active.ts,
    clock: active.clock,
    liveChart,
  });

  function handleChartPointerMove(event: MouseEvent<SVGSVGElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    setHoverIndex(
      nearestKalshiPointIndex(event.clientX, rect, timeline, CHART),
    );
  }

  return (
    <GameSection data-testid="mlb-kalshi-prediction" className={MLB_BOARD}>
      <Header asOf={lastGoodAsOf} />
      <div className="flex flex-col gap-3 @[520px]/game:flex-row @[520px]/game:items-stretch">
        <svg
          ref={svgRef}
          role="img"
          aria-label="Kalshi predictions chart"
          viewBox={`0 0 ${CHART.width} ${CHART.height}`}
          className="h-[240px] w-full min-w-0 cursor-crosshair @[520px]/game:h-[200px] @[520px]/game:flex-1"
          onMouseMove={handleChartPointerMove}
          onMouseLeave={() => setHoverIndex(null)}
        >
          {ticks.map((tick) => {
            const y = yForPct(tick, yMin, yMax);
            return (
              <g key={tick}>
                <line
                  x1={CHART.padLeft}
                  x2={CHART.padLeft + PLOT_WIDTH}
                  y1={y}
                  y2={y}
                  stroke={GRID}
                />
                <text
                  x={CHART.padLeft - 10}
                  y={y + chartLabelSize * 0.35}
                  fill="var(--text-muted)"
                  textAnchor="end"
                  style={{ fontSize: `${chartLabelSize}px` }}
                >
                  {`${tick}%`}
                </text>
              </g>
            );
          })}
          {labels.map((label) => (
            <line
              key={`grid-${label.key}`}
              x1={label.x}
              x2={label.x}
              y1={CHART.padTop}
              y2={CHART.padTop + PLOT_HEIGHT}
              stroke={GRID}
            />
          ))}
          <polyline
            data-testid="mlb-prediction-away-line"
            fill="none"
            stroke={awayColor}
            strokeWidth={3.5}
            strokeLinejoin="round"
            strokeLinecap="round"
            points={linePoints(
              timeline,
              "away_win_pct",
              minTs,
              maxTs,
              yMin,
              yMax,
            )}
          />
          <polyline
            data-testid="mlb-prediction-home-line"
            fill="none"
            stroke={homeColor}
            strokeWidth={3.5}
            strokeLinejoin="round"
            strokeLinecap="round"
            points={linePoints(
              timeline,
              "home_win_pct",
              minTs,
              maxTs,
              yMin,
              yMax,
            )}
          />
          {inspecting && !liveChart ? (
            <line
              data-testid="mlb-prediction-hover-line"
              x1={activeX}
              x2={activeX}
              y1={CHART.padTop}
              y2={CHART.padTop + PLOT_HEIGHT}
              stroke="rgba(243,235,218,0.45)"
              strokeDasharray="3 3"
              pointerEvents="none"
            />
          ) : null}
          <circle
            data-testid="mlb-prediction-away-dot"
            cx={activeX}
            cy={yForPct(active.away_win_pct, yMin, yMax)}
            r={4}
            fill={awayColor}
          />
          <circle
            data-testid="mlb-prediction-home-dot"
            cx={activeX}
            cy={yForPct(active.home_win_pct, yMin, yMax)}
            r={4}
            fill={homeColor}
          />
          {labels.map((label) => (
            <text
              key={label.key}
              x={label.x}
              y={CHART.height - 12}
              fill="var(--text-muted)"
              textAnchor="middle"
              style={{ fontSize: `${chartLabelSize}px` }}
            >
              {label.label}
            </text>
          ))}
        </svg>
        <div className="flex w-full shrink-0 flex-row items-center justify-around @[520px]/game:w-[4.75rem] @[520px]/game:flex-col">
          <div className="flex flex-col items-center gap-1.5">
            <TeamMark
              team={detail.away}
              testId="mlb-prediction-away-badge"
            />
            <p
              className="text-[22px] font-bold leading-none tabular-nums"
              style={{ color: awayColor }}
            >
              {`${awayPct}%`}
            </p>
          </div>
          <div className="flex items-center @[520px]/game:flex-1">
            <p className="text-[13px] text-muted">{statusLabel}</p>
          </div>
          <div className="flex flex-col items-center gap-1.5">
            <p
              className="text-[22px] font-bold leading-none tabular-nums"
              style={{ color: homeColor }}
            >
              {`${homePct}%`}
            </p>
            <TeamMark
              team={detail.home}
              testId="mlb-prediction-home-badge"
            />
          </div>
        </div>
      </div>
      <input
        type="range"
        min={0}
        max={timeline.length - 1}
        step={1}
        value={activeIndex}
        aria-label="Predictions timeline"
        aria-valuetext={`${statusLabel}, ${detail.away.abbrev} ${awayPct}%, ${detail.home.abbrev} ${homePct}%`}
        className="sr-only"
        onChange={(event) => setHoverIndex(Number(event.target.value))}
      />
      <PoweredByKalshi />
    </GameSection>
  );
}
