import { useEffect, useState, type MouseEvent } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { nbaBoardClass } from "./nbaGameLayout";
import { neonGlowColor } from "@/shared/lib/neonGlowColor";
import type { GameStatus } from "../lib/types";
import type { LiveChartLeague } from "../lib/liveWinProbabilityChart";

export type WinProbabilityChartTeam = {
  abbrev: string;
  name: string;
  color: string;
  logoUrl: string | null;
};

export type WinProbabilityChartDetail = {
  league: LiveChartLeague;
  status: GameStatus;
  away: WinProbabilityChartTeam;
  home: WinProbabilityChartTeam;
  winProbability: {
    timeline: Array<{
      period: number;
      clock: string;
      awayWinPct: number;
      homeWinPct: number;
    }>;
  } | null;
};
import {
  buildLiveChart,
  nearestSampleIndex,
} from "../lib/liveWinProbabilityChart";

function inkOn(hex: string): string {
  const match = /^#([0-9a-fA-F]{6})$/.exec(hex.trim());
  if (!match) return "#ffffff";
  const n = Number.parseInt(match[1], 16);
  const channels = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((channel) => {
    const s = channel / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  const luminance =
    0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
  return luminance > 0.4 ? "#12100c" : "#ffffff";
}

function TeamPip({
  team,
  color,
}: {
  team: WinProbabilityChartTeam;
  color: string;
}) {
  const [logoFailed, setLogoFailed] = useState(false);
  const showLogo = Boolean(team.logoUrl) && !logoFailed;

  if (showLogo && team.logoUrl) {
    return (
      <img
        src={team.logoUrl}
        alt={team.name}
        className="size-9 shrink-0 object-contain"
        onError={() => setLogoFailed(true)}
      />
    );
  }

  return (
    <span
      className="flex size-9 items-center justify-center rounded-full text-[10px] font-bold tracking-wide"
      style={{ backgroundColor: color, color: inkOn(color) }}
    >
      {team.abbrev}
    </span>
  );
}

export function LiveWinProbability({
  detail,
}: {
  detail: WinProbabilityChartDetail;
}) {
  const points = detail.winProbability?.timeline ?? [];
  const [activeIndex, setActiveIndex] = useState(
    Math.max(points.length - 1, 0),
  );
  const model = buildLiveChart(points, detail.league);
  const awayColor = neonGlowColor(detail.away.color);
  const homeColor = neonGlowColor(detail.home.color);

  useEffect(() => {
    const count = detail.winProbability?.timeline.length ?? 0;
    setActiveIndex(Math.max(count - 1, 0));
  }, [detail.winProbability]);

  const scrub = Math.min(Math.max(activeIndex, 0), Math.max(points.length - 1, 0));
  const activePoint = points[scrub] ?? null;
  const activeSample = model.samples[scrub] ?? null;
  const atEnd = points.length === 0 || scrub >= points.length - 1;
  const dotColor =
    activePoint && activePoint.homeWinPct > 50 ? homeColor : awayColor;
  const statusLabel =
    detail.status === "halftime"
      ? "Halftime"
      : detail.status === "final"
        ? "Final"
        : "Live";

  function handleChartPointerMove(event: MouseEvent<SVGSVGElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    setActiveIndex(nearestSampleIndex(event.clientX, rect, model.samples));
  }

  return (
    <GameSection
      className={nbaBoardClass(detail.league, false, "!p-3")}
      data-testid="wnba-game-flow"
    >
      <h2 className="text-center font-semibold text-c3">Win probability</h2>
      <div className="mt-3 flex items-stretch gap-2">
        <svg
          role="img"
          aria-label="Win probability chart"
          viewBox={`0 0 ${model.width} ${model.height}`}
          className="min-w-0 flex-1"
          onMouseMove={handleChartPointerMove}
        >
          {detail.status !== "final" && model.unplayedX != null ? (
            <rect
              data-testid="wp-unplayed"
              x={model.unplayedX}
              y={model.padTop}
              width={model.padLeft + model.plotWidth - model.unplayedX}
              height={model.plotHeight}
              fill="rgba(243,235,218,0.06)"
            />
          ) : null}
          {model.areas.awayFill ? (
            <path
              d={model.areas.awayFill}
              fill={awayColor}
              fillOpacity={0.62}
              stroke="none"
              data-wp-fill="away"
            />
          ) : null}
          {model.areas.homeFill ? (
            <path
              d={model.areas.homeFill}
              fill={homeColor}
              fillOpacity={0.62}
              stroke="none"
              data-wp-fill="home"
            />
          ) : null}
          {model.yTicks.map((tick) => (
            <line
              key={`y-${tick.y}`}
              x1={model.padLeft}
              x2={model.padLeft + model.plotWidth}
              y1={tick.y}
              y2={tick.y}
              stroke={
                tick.emphasize
                  ? "rgba(243,235,218,0.55)"
                  : "rgba(243,235,218,0.22)"
              }
              strokeWidth={tick.emphasize ? 1.25 : 1}
            />
          ))}
          {model.periods.map((period) =>
            period.lineX == null ? null : (
              <line
                key={period.label}
                x1={period.lineX}
                x2={period.lineX}
                y1={model.padTop}
                y2={model.padTop + model.plotHeight}
                stroke="rgba(243,235,218,0.22)"
              />
            ),
          )}
          {model.areas.awayStroke ? (
            <path
              d={model.areas.awayStroke}
              fill="none"
              stroke={awayColor}
              strokeWidth={2.25}
              strokeLinejoin="round"
              strokeLinecap="round"
              data-wp-stroke="away"
            />
          ) : null}
          {model.areas.homeStroke ? (
            <path
              d={model.areas.homeStroke}
              fill="none"
              stroke={homeColor}
              strokeWidth={2.25}
              strokeLinejoin="round"
              strokeLinecap="round"
              data-wp-stroke="home"
            />
          ) : null}
          {activeSample && !atEnd ? (
            <line
              x1={activeSample.x}
              x2={activeSample.x}
              y1={model.padTop}
              y2={model.padTop + model.plotHeight}
              stroke="rgba(243,235,218,0.45)"
              strokeDasharray="3 3"
              pointerEvents="none"
            />
          ) : null}
          {activeSample ? (
            <circle
              data-testid="wp-live-dot"
              cx={activeSample.x}
              cy={activeSample.y}
              r={5.5}
              fill={dotColor}
              pointerEvents="none"
            />
          ) : null}
          {model.yTicks.map((tick) => (
            <text
              key={`label-${tick.label}-${tick.y}`}
              x={model.padLeft - 8}
              y={tick.y}
              fill="var(--text-muted)"
              textAnchor="end"
              dominantBaseline="middle"
              style={{ fontSize: "13px" }}
            >
              {tick.label}
            </text>
          ))}
          {model.periods.map((period) => (
            <text
              key={`q-${period.label}`}
              x={period.labelX}
              y={model.height - 12}
              fill="var(--text-muted)"
              textAnchor="middle"
              style={{ fontSize: "13px" }}
            >
              {period.label}
            </text>
          ))}
        </svg>
        {activePoint ? (
          <div className="flex w-[4.75rem] shrink-0 flex-col items-center">
            <div className="flex flex-col items-center gap-1.5">
              <TeamPip team={detail.away} color={awayColor} />
              <p
                data-testid="wp-live-away-pct"
                className="text-[26px] font-bold leading-none tabular-nums"
                style={{ color: awayColor }}
              >
                {activePoint.awayWinPct}%
              </p>
            </div>
            <div className="flex flex-1 items-center">
              <p data-testid="wp-live-status" className="text-[13px] text-muted">
                {atEnd
                  ? statusLabel
                  : `Q${activePoint.period} ${activePoint.clock}`}
              </p>
            </div>
            <div className="flex flex-col items-center gap-1.5">
              <p
                data-testid="wp-live-home-pct"
                className="text-[26px] font-bold leading-none tabular-nums"
                style={{ color: homeColor }}
              >
                {activePoint.homeWinPct}%
              </p>
              <TeamPip team={detail.home} color={homeColor} />
            </div>
          </div>
        ) : null}
      </div>
      {points.length > 0 ? (
        <input
          type="range"
          min={0}
          max={points.length - 1}
          step={1}
          value={activeIndex}
          aria-label="Win probability timeline"
          aria-valuetext={
            activePoint
              ? `${atEnd ? statusLabel : `Q${activePoint.period} ${activePoint.clock}`}, ${detail.away.abbrev} ${activePoint.awayWinPct}%, ${detail.home.abbrev} ${activePoint.homeWinPct}%`
              : undefined
          }
          className="sr-only"
          onChange={(event) => {
            setActiveIndex(Number(event.target.value));
          }}
        />
      ) : null}
    </GameSection>
  );
}
