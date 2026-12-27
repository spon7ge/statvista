import { useId, useMemo, useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { nbaBoardClass } from "./nbaGameLayout";
import type { GameDetail, GameDetailShot, GameDetailTeam } from "../lib/types";

/** Full court in feet × 10 (94 × 50). ESPN half-court shots: x 0–50 width, y 0–47 from basket. */
const COURT_LENGTH = 940;
const COURT_WIDTH = 500;
/** Maple hardwood + painted white lines (dark gym fill hid the court). */
export const COURT_FILL = "#c4a36a";
const LINE = "rgba(255,255,255,0.7)";
const LINE_WIDTH = 1.5;

/** X 2D court art is 1168×784; inner hardwood is the same box on every team. */
const NBA_COURT_WIDTH = 1168;
const NBA_COURT_HEIGHT = 784;
/** Visible court plus hoops; every team file shares this opaque box. */
const NBA_COURT_CROP = { x: 20, y: 89, width: 1129, height: 599 };
const NBA_INNER = { left: 83, right: 1084, top: 121, bot: 653 };
/** Floor and its painted border, without the hoops that hang past the baselines. */
const NBA_COURT_DIM = { x: 75, y: 89, width: 1019, height: 599 };
/** ESPN y is feet from the basket; NBA rim sits 5.25 ft off the baseline. */
const RIM_FROM_BASELINE_FT = 5.25;

/** Court art is about 420px wide in the card, so 1px on screen is roughly 2.7 of these units. */
const MAKE_R = 9;
const MISS_ARM = 5.5;
const MISS_COLOR = "#f3ebda";
/** Darkens the court art so markers are the brightest thing on it. */
const COURT_DIM = "rgba(18,16,12,0.66)";
/** Lowest relative luminance a make's fill can have and still stand out on the dimmed court. */
const MIN_MAKE_LUMINANCE = 0.22;

/** X top-down court is 1189×584; painted hardwood matches x.com's inner box. */
const WNBA_COURT_WIDTH = 1189;
const WNBA_COURT_HEIGHT = 584;
/** The painted floor inside the transparent side margins. */
const WNBA_COURT_DIM = { x: 46, width: 1097 };
const WNBA_INNER = { left: 90, right: 1099, top: 30, bot: 550 };

const NBA_COURT_CODE: Record<string, string> = {
  ATL: "atl",
  BOS: "bos",
  BKN: "bkn",
  CHA: "cha",
  CHI: "chi",
  CLE: "cle",
  DAL: "dal",
  DEN: "den",
  DET: "det",
  GS: "gsw",
  GSW: "gsw",
  HOU: "hou",
  IND: "ind",
  LAC: "lac",
  LAL: "lal",
  MEM: "mem",
  MIA: "mia",
  MIL: "mil",
  MIN: "min",
  NO: "nop",
  NOP: "nop",
  NY: "nyk",
  NYK: "nyk",
  OKC: "okc",
  ORL: "orl",
  PHI: "phi",
  PHO: "phx",
  PHX: "phx",
  POR: "por",
  SAC: "sac",
  SA: "sas",
  SAS: "sas",
  TOR: "tor",
  UTA: "uta",
  UTAH: "uta",
  WAS: "was",
  WSH: "was",
};

type PeriodFilter = "all" | number;
type BasketSide = "left" | "right";
type ResultFilter = "all" | "made" | "missed";

function quarterLabel(period: number): string {
  if (period <= 4) return `${period}Q`;
  const ot = period - 4;
  return ot === 1 ? "OT" : `${ot}OT`;
}

/** Map ESPN half-court (x,y) onto one end of a landscape full court. */
export function toFullCourtPoint(
  shot: Pick<GameDetailShot, "x" | "y">,
  side: BasketSide,
): { cx: number; cy: number } {
  const cy = shot.x * 10;
  const along = shot.y * 10;
  const cx = side === "left" ? along : COURT_LENGTH - along;
  return { cx, cy };
}

export function nbaCourtImageUrl(homeAbbrev: string): string | null {
  const code = NBA_COURT_CODE[homeAbbrev.trim().toUpperCase()];
  if (!code) return null;
  return `${import.meta.env.BASE_URL}nba-courts/${code}.webp`;
}

/** Map ESPN basket-origin shots onto the home team's 2D court image. */
export function toNbaCourtPoint(
  shot: Pick<GameDetailShot, "x" | "y">,
  side: BasketSide,
): { cx: number; cy: number } {
  const alongFt = Math.min(
    94,
    Math.max(0, shot.y + RIM_FROM_BASELINE_FT),
  );
  const widthFt = Math.min(50, Math.max(0, shot.x));
  const innerLength = NBA_INNER.right - NBA_INNER.left;
  const innerWidth = NBA_INNER.bot - NBA_INNER.top;
  const fromLeft = NBA_INNER.left + (alongFt / 94) * innerLength;
  const cx =
    side === "left"
      ? fromLeft
      : NBA_INNER.right - (alongFt / 94) * innerLength;
  const cy = NBA_INNER.top + (widthFt / 50) * innerWidth;
  return { cx, cy };
}

export function wnbaCourtImageUrl(): string {
  return `${import.meta.env.BASE_URL}wnba-court.webp`;
}

export function wnbaCourtPadsUrl(): string {
  return `${import.meta.env.BASE_URL}wnba-court-pads.png`;
}

function hardwoodLabelPad(
  visibleLeft: number,
  visibleRight: number,
  innerLeft: number,
  innerRight: number,
): { paddingLeft: string; paddingRight: string } {
  const width = visibleRight - visibleLeft;
  return {
    paddingLeft: `${((innerLeft - visibleLeft) / width) * 100}%`,
    paddingRight: `${((visibleRight - innerRight) / width) * 100}%`,
  };
}

/** Map ESPN basket-origin shots onto the x.com top-down court. */
export function toWnbaCourtPoint(
  shot: Pick<GameDetailShot, "x" | "y">,
  side: BasketSide,
): { cx: number; cy: number } {
  const alongFt = Math.min(94, Math.max(0, shot.y + RIM_FROM_BASELINE_FT));
  const widthFt = Math.min(50, Math.max(0, shot.x));
  const innerLength = WNBA_INNER.right - WNBA_INNER.left;
  const innerWidth = WNBA_INNER.bot - WNBA_INNER.top;
  const fromLeft = WNBA_INNER.left + (alongFt / 94) * innerLength;
  const cx =
    side === "left"
      ? fromLeft
      : WNBA_INNER.right - (alongFt / 94) * innerLength;
  const cy = WNBA_INNER.top + (widthFt / 50) * innerWidth;
  return { cx, cy };
}

function luminance([r, g, b]: number[]): number {
  const [lr, lg, lb] = [r!, g!, b!].map((v) => {
    const c = v / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * lr! + 0.7152 * lg! + 0.0722 * lb!;
}

/** Lighten dark team colors (navy, black) until a make reads as filled on the dimmed court. */
export function makeFill(color: string): string {
  const hex = /^#([0-9a-f]{6})$/i.exec(color.trim())?.[1];
  if (!hex) return color;
  let rgb = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16));
  if (luminance(rgb) >= MIN_MAKE_LUMINANCE) return color;
  // Scale up first so navy stays blue, then mix in white once a channel is full.
  const peak = Math.max(...rgb);
  if (peak > 0) {
    const room = 255 / peak;
    for (let k = 1.05; k <= room && luminance(rgb) < MIN_MAKE_LUMINANCE; k += 0.05) {
      rgb = [0, 2, 4].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * k));
    }
  }
  while (luminance(rgb) < MIN_MAKE_LUMINANCE) {
    rgb = rgb.map((v) => Math.min(255, Math.ceil(v + (255 - v) * 0.06)));
  }
  return `#${rgb.map((v) => v.toString(16).padStart(2, "0")).join("")}`;
}

/** Misses first, so a make is never hidden under an X. */
function missesFirst(shots: GameDetailShot[]): GameDetailShot[] {
  return [...shots].sort((a, b) => Number(a.made) - Number(b.made));
}

function MakeGlyph({ cx, cy, color }: { cx: number; cy: number; color: string }) {
  return (
    <circle
      cx={cx}
      cy={cy}
      r={MAKE_R}
      fill={color}
      stroke="#fff"
      strokeWidth={2}
    />
  );
}

function MissGlyph({ cx, cy }: { cx: number; cy: number }) {
  return (
    <path
      d={`M ${cx - MISS_ARM} ${cy - MISS_ARM} l ${2 * MISS_ARM} ${2 * MISS_ARM} m 0 ${-2 * MISS_ARM} l ${-2 * MISS_ARM} ${2 * MISS_ARM}`}
      fill="none"
      stroke={MISS_COLOR}
      strokeWidth={2.5}
      strokeLinecap="round"
      opacity={0.7}
    />
  );
}

function ShotMarker({
  shot,
  cx,
  cy,
  color,
}: {
  shot: GameDetailShot;
  cx: number;
  cy: number;
  color: string;
}) {
  return (
    <g
      data-shot-id={shot.id}
      data-cx={String(Math.round(cx * 100) / 100)}
      data-cy={String(Math.round(cy * 100) / 100)}
      role="img"
      aria-label={`${shot.playerName} ${shot.made ? "made" : "missed"} shot`}
    >
      {shot.made ? (
        <MakeGlyph cx={cx} cy={cy} color={color} />
      ) : (
        <MissGlyph cx={cx} cy={cy} />
      )}
    </g>
  );
}

function TeamLogo({
  team,
  x,
  y,
}: {
  team: GameDetailTeam;
  x: number;
  y: number;
}) {
  if (!team.logoUrl) return null;
  const size = 48;
  return (
    <image
      href={team.logoUrl}
      x={x - size / 2}
      y={y - size / 2}
      width={size}
      height={size}
      opacity={0.9}
      aria-hidden
    />
  );
}

/** Paint + rim + 3PT for one basket end. */
function BasketEnd({ side }: { side: BasketSide }) {
  const mirror = (x: number) => (side === "left" ? x : COURT_LENGTH - x);
  const paintLeft = mirror(0);
  const paintRight = mirror(190);
  const paintX = Math.min(paintLeft, paintRight);
  const ftX = mirror(190);
  const rimX = mirror(52.5);
  const boardX = mirror(40);
  const restrictY1 = 210;
  const restrictY2 = 290;
  const baseline = mirror(0);
  const cornerDepth = mirror(140);
  const arcStartY = 33;
  const arcEndY = 467;

  // 3PT: sideline corners from baseline, then arc around the rim.
  const threePath =
    side === "left"
      ? `M ${baseline} ${arcStartY}
         L ${cornerDepth} ${arcStartY}
         A 237 237 0 0 1 ${cornerDepth} ${arcEndY}
         L ${baseline} ${arcEndY}`
      : `M ${baseline} ${arcStartY}
         L ${cornerDepth} ${arcStartY}
         A 237 237 0 0 0 ${cornerDepth} ${arcEndY}
         L ${baseline} ${arcEndY}`;

  return (
    <g>
      <rect
        x={paintX}
        y={170}
        width={190}
        height={160}
        fill="none"
        stroke={LINE}
        strokeWidth={LINE_WIDTH}
      />
      <line
        x1={ftX}
        y1={170}
        x2={ftX}
        y2={330}
        stroke={LINE}
        strokeWidth={LINE_WIDTH}
      />
      {/* Free-throw circle toward midcourt (solid) + back half dashed */}
      <path
        d={
          side === "left"
            ? `M ${ftX} 190 A 60 60 0 0 1 ${ftX} 310`
            : `M ${ftX} 190 A 60 60 0 0 0 ${ftX} 310`
        }
        fill="none"
        stroke={LINE}
        strokeWidth={LINE_WIDTH}
      />
      <path
        d={
          side === "left"
            ? `M ${ftX} 190 A 60 60 0 0 0 ${ftX} 310`
            : `M ${ftX} 190 A 60 60 0 0 1 ${ftX} 310`
        }
        fill="none"
        stroke={LINE}
        strokeWidth={LINE_WIDTH}
        strokeDasharray="6 6"
      />
      <path
        d={
          side === "left"
            ? `M ${rimX} ${restrictY1} A 40 40 0 0 1 ${rimX} ${restrictY2}`
            : `M ${rimX} ${restrictY1} A 40 40 0 0 0 ${rimX} ${restrictY2}`
        }
        fill="none"
        stroke={LINE}
        strokeWidth={LINE_WIDTH}
      />
      <line
        x1={boardX}
        y1={220}
        x2={boardX}
        y2={280}
        stroke={LINE}
        strokeWidth={2}
      />
      <circle
        cx={rimX}
        cy={250}
        r={7.5}
        fill="none"
        stroke={LINE}
        strokeWidth={LINE_WIDTH}
      />
      <path
        d={threePath}
        fill="none"
        stroke={LINE}
        strokeWidth={LINE_WIDTH}
      />
    </g>
  );
}

function FullCourtMarkings() {
  return (
    <g aria-hidden>
      <rect
        x={0}
        y={0}
        width={COURT_LENGTH}
        height={COURT_WIDTH}
        rx={8}
        fill={COURT_FILL}
        stroke={LINE}
        strokeWidth={LINE_WIDTH}
      />
      <line
        x1={COURT_LENGTH / 2}
        y1={0}
        x2={COURT_LENGTH / 2}
        y2={COURT_WIDTH}
        stroke={LINE}
        strokeWidth={LINE_WIDTH}
      />
      <circle
        cx={COURT_LENGTH / 2}
        cy={COURT_WIDTH / 2}
        r={60}
        fill="none"
        stroke={LINE}
        strokeWidth={LINE_WIDTH}
      />
      <BasketEnd side="left" />
      <BasketEnd side="right" />
    </g>
  );
}

export function ShotChart({ detail }: { detail: GameDetail }) {
  const [periodFilter, setPeriodFilter] = useState<PeriodFilter>("all");
  const [resultFilter, setResultFilter] = useState<ResultFilter>("all");

  const periods = useMemo(() => {
    const set = new Set(detail.shots.map((shot) => shot.period));
    for (const play of detail.plays) set.add(play.period);
    return Array.from(set)
      .filter((p) => p > 0)
      .sort((a, b) => a - b);
  }, [detail.shots, detail.plays]);

  const periodShots = detail.shots.filter(
    (shot) => periodFilter === "all" || shot.period === periodFilter,
  );
  const visibleShots = missesFirst(
    periodShots.filter(
      (shot) =>
        resultFilter === "all" || shot.made === (resultFilter === "made"),
    ),
  );

  const awayShots = periodShots.filter((s) => s.teamId === detail.away.id);
  const homeShots = periodShots.filter((s) => s.teamId === detail.home.id);
  const awayFgm = awayShots.filter((s) => s.made).length;
  const homeFgm = homeShots.filter((s) => s.made).length;
  const awayFga = awayShots.length;
  const homeFga = homeShots.length;

  function teamColor(teamId: string): string {
    if (teamId === detail.away.id) return makeFill(detail.away.color);
    if (teamId === detail.home.id) return makeFill(detail.home.color);
    return "#9ca3af";
  }

  function sideForTeam(teamId: string): BasketSide {
    return teamId === detail.home.id ? "right" : "left";
  }

  const periodFilters: { value: PeriodFilter; label: string }[] = [
    { value: "all", label: "All" },
    ...periods.map((period) => ({
      value: period as PeriodFilter,
      label: quarterLabel(period),
    })),
  ];

  const padsFilterId = useId().replace(/:/g, "");
  const nbaCourtUrl =
    detail.league === "nba" ? nbaCourtImageUrl(detail.home.abbrev) : null;
  const wnbaCourt = detail.league === "wnba";
  const totalsPad = wnbaCourt
    ? hardwoodLabelPad(0, WNBA_COURT_WIDTH, WNBA_INNER.left, WNBA_INNER.right)
    : nbaCourtUrl
      ? hardwoodLabelPad(
          NBA_COURT_CROP.x,
          NBA_COURT_CROP.x + NBA_COURT_CROP.width,
          NBA_INNER.left,
          NBA_INNER.right,
        )
      : undefined;

  return (
    <GameSection
      className={nbaBoardClass(detail.league, false, "!p-3")}
      data-testid="wnba-shot-chart"
    >
      <h2 className="sr-only">Shot chart</h2>

      <div className="mb-3 flex justify-center">
        <div
          className="flex rounded-full bg-c2 p-1"
          role="group"
          aria-label="Period filter"
        >
          {periodFilters.map((f) => (
            <button
              key={String(f.value)}
              type="button"
              onClick={() => setPeriodFilter(f.value)}
              aria-pressed={periodFilter === f.value}
              className={`rounded-full px-3 py-1.5 text-[13px] font-semibold transition-colors ${
                periodFilter === f.value
                  ? "bg-[var(--white)] text-c1"
                  : "text-c3 hover:text-c4"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      <div
        className={`@container ${nbaCourtUrl ? "-mx-[13px]" : ""}`}
        data-testid="shot-chart-court"
      >
        {wnbaCourt ? (
          <div
            className="relative overflow-hidden"
            style={{
              aspectRatio: `${WNBA_COURT_WIDTH} / ${WNBA_COURT_HEIGHT}`,
            }}
          >
            <img
              src={wnbaCourtImageUrl()}
              alt="Top-down court"
              width={WNBA_COURT_WIDTH}
              height={WNBA_COURT_HEIGHT}
              className="absolute inset-0 h-full w-full"
            />
            <svg
              viewBox={`0 0 ${WNBA_COURT_WIDTH} ${WNBA_COURT_HEIGHT}`}
              className="absolute inset-0 h-full w-full"
              role="img"
              aria-label="Full-court shot chart"
            >
              <defs>
                <filter id={padsFilterId}>
                  <feFlood floodColor={detail.home.color} result="tint" />
                  <feBlend
                    in="SourceGraphic"
                    in2="tint"
                    mode="multiply"
                    result="shaded"
                  />
                  <feComposite
                    in="shaded"
                    in2="SourceGraphic"
                    operator="in"
                  />
                </filter>
              </defs>
              <image
                href={wnbaCourtPadsUrl()}
                width={WNBA_COURT_WIDTH}
                height={WNBA_COURT_HEIGHT}
                filter={`url(#${padsFilterId})`}
                aria-hidden
              />
              <rect
                x={WNBA_COURT_DIM.x}
                width={WNBA_COURT_DIM.width}
                height={WNBA_COURT_HEIGHT}
                fill={COURT_DIM}
                aria-hidden
              />
              {visibleShots.map((shot) => {
                const { cx, cy } = toWnbaCourtPoint(
                  shot,
                  sideForTeam(shot.teamId),
                );
                return (
                  <ShotMarker
                    key={shot.id}
                    shot={shot}
                    cx={cx}
                    cy={cy}
                    color={teamColor(shot.teamId)}
                  />
                );
              })}
            </svg>
          </div>
        ) : nbaCourtUrl ? (
          <div
            className="relative overflow-hidden"
            style={{
              aspectRatio: `${NBA_COURT_CROP.width} / ${NBA_COURT_CROP.height}`,
            }}
          >
            <img
              src={nbaCourtUrl}
              alt={`${detail.home.name} court`}
              width={NBA_COURT_WIDTH}
              height={NBA_COURT_HEIGHT}
              className="absolute max-w-none"
              style={{
                width: `${(NBA_COURT_WIDTH / NBA_COURT_CROP.width) * 100}%`,
                left: `${(-NBA_COURT_CROP.x / NBA_COURT_CROP.width) * 100}%`,
                top: `${(-NBA_COURT_CROP.y / NBA_COURT_CROP.height) * 100}%`,
              }}
            />
            <svg
              viewBox={`${NBA_COURT_CROP.x} ${NBA_COURT_CROP.y} ${NBA_COURT_CROP.width} ${NBA_COURT_CROP.height}`}
              className="absolute inset-0 h-full w-full"
              role="img"
              aria-label="Full-court shot chart"
            >
              <rect
                x={NBA_COURT_DIM.x}
                y={NBA_COURT_DIM.y}
                width={NBA_COURT_DIM.width}
                height={NBA_COURT_DIM.height}
                fill={COURT_DIM}
                aria-hidden
              />
              {visibleShots.map((shot) => {
                const { cx, cy } = toNbaCourtPoint(
                  shot,
                  sideForTeam(shot.teamId),
                );
                return (
                  <ShotMarker
                    key={shot.id}
                    shot={shot}
                    cx={cx}
                    cy={cy}
                    color={teamColor(shot.teamId)}
                  />
                );
              })}
            </svg>
          </div>
        ) : (
          <svg
            viewBox={`0 0 ${COURT_LENGTH} ${COURT_WIDTH}`}
            className="mx-auto block w-full max-w-full"
            role="img"
            aria-label="Full-court shot chart"
          >
            <FullCourtMarkings />

            <TeamLogo team={detail.away} x={COURT_LENGTH / 2 - 40} y={56} />
            <TeamLogo team={detail.home} x={COURT_LENGTH / 2 + 40} y={56} />

            {visibleShots.map((shot) => {
              const color = teamColor(shot.teamId);
              const { cx, cy } = toFullCourtPoint(shot, sideForTeam(shot.teamId));
              return (
                <ShotMarker
                  key={shot.id}
                  shot={shot}
                  cx={cx}
                  cy={cy}
                  color={color}
                />
              );
            })}
          </svg>
        )}

        <div
          className="mt-2 flex flex-wrap items-center justify-between gap-y-2 text-[13px] font-medium tabular-nums text-c3"
          style={totalsPad}
        >
          <span>
            {detail.away.abbrev} {awayFgm}/{awayFga}
          </span>
          <div
            className="order-last flex w-full justify-center gap-1.5 @min-[380px]:order-none @min-[380px]:w-auto"
            role="group"
            aria-label="Makes and misses"
          >
            {(["made", "missed"] as const).map((result) => {
              const selected = resultFilter === result;
              return (
                <button
                  key={result}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => setResultFilter(selected ? "all" : result)}
                  className={`flex min-h-9 items-center gap-1.5 rounded-full border px-2.5 text-[13px] font-semibold text-c3 transition-colors hover:border-c4 ${
                    selected ? "border-c4" : "border-line"
                  } ${resultFilter !== "all" && !selected ? "opacity-60" : ""}`}
                >
                  <svg viewBox="0 0 24 24" className="size-4" aria-hidden>
                    {result === "made" ? (
                      <MakeGlyph cx={12} cy={12} color={MISS_COLOR} />
                    ) : (
                      <MissGlyph cx={12} cy={12} />
                    )}
                  </svg>
                  {result === "made" ? "Made" : "Missed"}
                </button>
              );
            })}
          </div>
          <span>
            {detail.home.abbrev} {homeFgm}/{homeFga}
          </span>
        </div>
      </div>
    </GameSection>
  );
}
