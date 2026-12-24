/**
 * Home win% grows downward so the away team occupies the top half,
 * matching a mirrored broadcast win-probability chart.
 */
export const LIVE_CHART = {
  width: 640,
  height: 300,
  padLeft: 52,
  padRight: 10,
  padTop: 18,
  padBottom: 36,
} as const;

const PLOT_WIDTH = LIVE_CHART.width - LIVE_CHART.padLeft - LIVE_CHART.padRight;
const PLOT_HEIGHT = LIVE_CHART.height - LIVE_CHART.padTop - LIVE_CHART.padBottom;
const OT_PERIOD_SECONDS = 5 * 60;

export type LiveChartInputPoint = {
  period: number;
  clock: string;
  homeWinPct: number;
};

export type LiveChartSample = {
  x: number;
  y: number;
  homeWinPct: number;
};

export type LiveChartModel = {
  width: number;
  height: number;
  padLeft: number;
  padRight: number;
  padTop: number;
  padBottom: number;
  plotWidth: number;
  plotHeight: number;
  midY: number;
  samples: LiveChartSample[];
  areas: {
    homeFill: string;
    awayFill: string;
    homeStroke: string;
    awayStroke: string;
  };
  yTicks: { label: string; y: number; emphasize: boolean }[];
  periods: { label: string; labelX: number; lineX: number | null }[];
  unplayedX: number | null;
};

function round1(value: number): number {
  return Math.round(value * 10) / 10;
}

export type LiveChartLeague = "nba" | "wnba" | "nfl";

function quarterSeconds(league: LiveChartLeague): number {
  if (league === "nba") return 12 * 60;
  if (league === "nfl") return 15 * 60;
  return 10 * 60;
}

function periodSeconds(
  period: number,
  quarterLen: number,
  league: LiveChartLeague,
): number {
  if (period <= 4) return quarterLen;
  return league === "nfl" ? 10 * 60 : OT_PERIOD_SECONDS;
}

export function parseClockToSeconds(clock: string): number | null {
  const raw = clock.trim();
  const mmss = /^(\d+):(\d{1,2}(?:\.\d+)?)$/.exec(raw);
  if (mmss) {
    const seconds = Number(mmss[2]);
    if (seconds >= 60) return null;
    return Number(mmss[1]) * 60 + seconds;
  }
  const secs = /^(\d+(?:\.\d+)?)$/.exec(raw);
  if (secs) return Number(secs[1]);
  return null;
}

export function elapsedSeconds(
  period: number,
  clock: string,
  quarterLen: number,
  league: LiveChartLeague,
): number | null {
  if (period < 1) return null;
  const remaining = parseClockToSeconds(clock);
  if (remaining == null) return null;
  const len = periodSeconds(period, quarterLen, league);
  const clamped = Math.min(Math.max(remaining, 0), len);
  let prior = 0;
  for (let p = 1; p < period; p += 1) {
    prior += periodSeconds(p, quarterLen, league);
  }
  return prior + (len - clamped);
}

function xForElapsed(elapsed: number, totalSeconds: number): number {
  if (totalSeconds <= 0) return LIVE_CHART.padLeft;
  const t = Math.min(Math.max(elapsed / totalSeconds, 0), 1);
  return round1(LIVE_CHART.padLeft + t * PLOT_WIDTH);
}

function yForHomeWinPct(pct: number): number {
  const clamped = Math.min(Math.max(pct, 0), 100);
  return round1(LIVE_CHART.padTop + (clamped / 100) * PLOT_HEIGHT);
}

function periodLabel(period: number): string {
  if (period <= 4) return `Q${period}`;
  if (period === 5) return "OT";
  return `OT${period - 4}`;
}

type Side = "home" | "away";

function sideOf(pct: number): Side | "even" {
  if (pct > 50) return "home";
  if (pct < 50) return "away";
  return "even";
}

function crossAt(a: LiveChartSample, b: LiveChartSample, midY: number): LiveChartSample {
  const t = (50 - a.homeWinPct) / (b.homeWinPct - a.homeWinPct);
  return {
    x: round1(a.x + (b.x - a.x) * t),
    y: midY,
    homeWinPct: 50,
  };
}

function buildAreas(samples: LiveChartSample[], midY: number): LiveChartModel["areas"] {
  const empty = { homeFill: "", awayFill: "", homeStroke: "", awayStroke: "" };
  if (samples.length < 2) return empty;

  const runs: { side: Side; pts: LiveChartSample[] }[] = [];
  const add = (side: Side, pt: LiveChartSample) => {
    const last = runs[runs.length - 1];
    if (last && last.side === side) last.pts.push(pt);
    else runs.push({ side, pts: [pt] });
  };

  for (let i = 0; i < samples.length; i += 1) {
    const pt = samples[i];
    const side = sideOf(pt.homeWinPct);
    if (i > 0) {
      const prev = samples[i - 1];
      const prevSide = sideOf(prev.homeWinPct);
      if (prevSide !== "even" && side !== "even" && prevSide !== side) {
        const cross = crossAt(prev, pt, midY);
        add(prevSide, cross);
        add(side, cross);
      } else if (prevSide === "even" && side !== "even") {
        add(side, prev);
      } else if (prevSide !== "even" && side === "even") {
        add(prevSide, pt);
      }
    }
    if (side !== "even") add(side, pt);
  }

  const fills: Record<Side, string[]> = { home: [], away: [] };
  const strokes: Record<Side, string[]> = { home: [], away: [] };
  for (const run of runs) {
    if (run.pts.length < 2) continue;
    const line = run.pts
      .map((pt, index) => `${index === 0 ? "M" : "L"}${pt.x} ${pt.y}`)
      .join(" ");
    const first = run.pts[0];
    const last = run.pts[run.pts.length - 1];
    fills[run.side].push(
      `${line} L${last.x} ${midY} L${first.x} ${midY} Z`,
    );
    strokes[run.side].push(line);
  }

  return {
    homeFill: fills.home.join(" "),
    awayFill: fills.away.join(" "),
    homeStroke: strokes.home.join(" "),
    awayStroke: strokes.away.join(" "),
  };
}

export function buildLiveChart(
  points: LiveChartInputPoint[],
  league: LiveChartLeague,
): LiveChartModel {
  const quarterLen = quarterSeconds(league);
  const periodCount = Math.max(
    4,
    ...points.map((point) => (point.period > 0 ? point.period : 0)),
  );
  let totalSeconds = 0;
  for (let period = 1; period <= periodCount; period += 1) {
    totalSeconds += periodSeconds(period, quarterLen, league);
  }

  const samples: LiveChartSample[] = points.map((point, index) => {
    const elapsed = elapsedSeconds(point.period, point.clock, quarterLen, league);
    const fallback =
      points.length <= 1 ? 0 : (index / (points.length - 1)) * totalSeconds;
    const homeWinPct = Math.min(Math.max(point.homeWinPct, 0), 100);
    return {
      x: xForElapsed(elapsed ?? fallback, totalSeconds),
      y: yForHomeWinPct(homeWinPct),
      homeWinPct,
    };
  });

  const midY = yForHomeWinPct(50);
  const endX = xForElapsed(totalSeconds, totalSeconds);
  const playedX =
    samples.length === 0 ? LIVE_CHART.padLeft : Math.max(...samples.map((sample) => sample.x));
  const yTicks = [
    { label: "100%", y: yForHomeWinPct(0), emphasize: false },
    { label: "75%", y: yForHomeWinPct(25), emphasize: false },
    { label: "50%", y: midY, emphasize: true },
    { label: "75%", y: yForHomeWinPct(75), emphasize: false },
    { label: "100%", y: yForHomeWinPct(100), emphasize: false },
  ];

  let cursor = 0;
  const periods = [];
  for (let period = 1; period <= periodCount; period += 1) {
    const len = periodSeconds(period, quarterLen, league);
    periods.push({
      label: periodLabel(period),
      labelX: xForElapsed(cursor + len / 2, totalSeconds),
      lineX: period === 1 ? null : xForElapsed(cursor, totalSeconds),
    });
    cursor += len;
  }

  return {
    ...LIVE_CHART,
    plotWidth: PLOT_WIDTH,
    plotHeight: PLOT_HEIGHT,
    midY,
    samples,
    areas: buildAreas(samples, midY),
    yTicks,
    periods,
    unplayedX: endX - playedX < 1 ? null : playedX,
  };
}

export function nearestSampleIndex(
  clientX: number,
  rect: { left: number; width: number },
  samples: { x: number }[],
): number {
  if (samples.length <= 1 || rect.width <= 0) return 0;
  const viewX = ((clientX - rect.left) / rect.width) * LIVE_CHART.width;
  let best = 0;
  let bestDist = Infinity;
  samples.forEach((sample, index) => {
    const dist = Math.abs(sample.x - viewX);
    if (dist < bestDist) {
      bestDist = dist;
      best = index;
    }
  });
  return best;
}
