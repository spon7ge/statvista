import { GameSection } from "@/shared/ui/GameSection";
import type { NflGameDetail, NflGameDetailTeam } from "./types";

const FIELD_YARDS = 100;
const VIEW_W = 1200;
const VIEW_H = 410;
const GOAL_FAR_Y = 212.21556907578162;
const GOAL_NEAR_Y = 356.47145817633816;
const GOAL_FAR_LEFT = 214.84503230151722;
const GOAL_FAR_RIGHT = 985.1549676984828;
const GOAL_NEAR_LEFT = 133.86638518328795;
const GOAL_NEAR_RIGHT = 1066.1336148167122;
const SURFACE_PATH =
  "M126.97379601915898 228.3079682303535 Q135.9128228801299 215.03793436533115 151.9128228801299 215.03793436533115 L1048.0871771198701 215.03793436533115 Q1064.0871771198701 215.03793436533115 1073.026203980841 228.3079682303535 L1148.5057236859698 340.35772467262103 Q1157.4447505469407 353.6277585376434 1141.4447505469407 353.6277585376434 L58.555249453059446 353.6277585376434 Q42.555249453059446 353.6277585376434 51.49427631403037 340.35772467262103 Z";
const LEFT_END_ZONE_PATH =
  "M126.97379601915898 228.3079682303535 Q135.9128228801299 215.03793436533115 151.9128228801299 215.03793436533115 L210.26068573344156 215.03793436533115 Q213.26068573344156 215.03793436533115 211.79217957320483 217.65394079830236 L136.93121403778625 351.01175210467215 Q135.46270787754952 353.6277585376434 132.46270787754952 353.6277585376434 L58.555249453059446 353.6277585376434 Q42.555249453059446 353.6277585376434 51.49427631403037 340.35772467262103 Z";
const RIGHT_END_ZONE_PATH =
  "M1073.026203980841 228.3079682303535 Q1064.0871771198701 215.03793436533115 1048.0871771198701 215.03793436533115 L989.7393142665585 215.03793436533115 Q986.7393142665585 215.03793436533115 988.2078204267953 217.65394079830236 L1063.0687859622137 351.01175210467215 Q1064.5372921224505 353.6277585376434 1067.5372921224505 353.6277585376434 L1141.4447505469407 353.6277585376434 Q1157.4447505469407 353.6277585376434 1148.5057236859698 340.35772467262103 Z";

type Point = { x: number; y: number };

export function nflFieldImageUrl(): string {
  return `${import.meta.env.BASE_URL}nfl-field.png`;
}

function possessionTeam(detail: NflGameDetail): NflGameDetailTeam | null {
  const id = detail.situation?.possessionTeamId;
  if (id === detail.away.id) return detail.away;
  if (id === detail.home.id) return detail.home;
  return null;
}

function yardsFromOwn(yardsToEndzone: number | null): number | null {
  if (yardsToEndzone == null) return null;
  return Math.min(Math.max(FIELD_YARDS - yardsToEndzone, 0), FIELD_YARDS);
}

function yardsFromAway(
  detail: NflGameDetail,
  yardsToEndzone: number | null,
): number | null {
  if (yardsToEndzone == null) return null;
  const offense = possessionTeam(detail);
  if (offense?.id === detail.home.id) {
    return Math.min(Math.max(yardsToEndzone, 0), FIELD_YARDS);
  }
  return Math.min(Math.max(FIELD_YARDS - yardsToEndzone, 0), FIELD_YARDS);
}

function projectYard(yardsFromAwayGoal: number, v: number): Point {
  const t = Math.min(Math.max(yardsFromAwayGoal, 0), FIELD_YARDS) / FIELD_YARDS;
  const farX = GOAL_FAR_LEFT + (GOAL_FAR_RIGHT - GOAL_FAR_LEFT) * t;
  const nearX = GOAL_NEAR_LEFT + (GOAL_NEAR_RIGHT - GOAL_NEAR_LEFT) * t;
  return {
    x: farX + (nearX - farX) * v,
    y: GOAL_FAR_Y + (GOAL_NEAR_Y - GOAL_FAR_Y) * v,
  };
}

function nameTokens(name: string): string[] {
  return name
    .split(/[^A-Za-z]+/)
    .filter((token) => token.length > 2 && token !== "III" && token !== "Jr");
}

function pinImageUrl(
  detail: NflGameDetail,
  offense: NflGameDetailTeam | null,
): string | null {
  const text = (
    detail.situation?.lastPlayText ??
    detail.lastPlayText ??
    ""
  ).toLowerCase();
  const athletes = [
    ...(detail.boxScore?.away.flatMap((group) => group.athletes) ?? []),
    ...(detail.boxScore?.home.flatMap((group) => group.athletes) ?? []),
  ];
  for (const athlete of athletes) {
    if (
      athlete.headshotUrl &&
      nameTokens(athlete.name).some((token) => text.includes(token.toLowerCase()))
    ) {
      return athlete.headshotUrl;
    }
  }
  for (const leader of detail.gameLeaders?.leaders ?? []) {
    if (
      leader.headshotUrl &&
      nameTokens(leader.name).some((token) => text.includes(token.toLowerCase()))
    ) {
      return leader.headshotUrl;
    }
  }
  return offense?.logoUrl ?? null;
}

function YardNumber({
  yardsFromAwayGoal,
  label,
  testId,
  arrow,
}: {
  yardsFromAwayGoal: number;
  label: string;
  testId: string;
  arrow?: "left" | "right";
}) {
  const point = projectYard(yardsFromAwayGoal, 0.8);
  const skew = arrow === "left" ? -0.176 : arrow === "right" ? 0.176 : 0;
  return (
    <g
      data-testid={testId}
      transform={`matrix(1 0 ${skew} 0.52 ${point.x} ${point.y})`}
      fill="#ffffff"
      fillOpacity="0.8"
    >
      <text
        textAnchor="middle"
        dominantBaseline="central"
        style={{ fontSize: "46px", fontWeight: 700 }}
      >
        {label}
      </text>
      {arrow === "left" ? <path d="M-53 0 L-39 -9 L-39 9 Z" /> : null}
      {arrow === "right" ? <path d="M53 0 L39 -9 L39 9 Z" /> : null}
    </g>
  );
}

function EndZone({
  team,
  side,
}: {
  team: NflGameDetailTeam;
  side: "left" | "right";
}) {
  const logoTransform =
    side === "left"
      ? "matrix(0.29 -0.47 1 0 119.43 304.36)"
      : "matrix(0.29 0.47 -1 0 1040.89 240.10)";
  const textTransform =
    side === "left"
      ? "matrix(0.29 -0.47 1 0 146.87 259.92)"
      : "matrix(0.29 0.47 -1 0 1075.46 296.08)";
  return (
    <g data-testid={`nfl-field-endzone-${side}`}>
      <path
        d={side === "left" ? LEFT_END_ZONE_PATH : RIGHT_END_ZONE_PATH}
        fill={team.color}
        fillOpacity="0.8"
      />
      {team.logoUrl ? (
        <g transform={logoTransform}>
          <image
            href={team.logoUrl}
            width="63"
            height="63"
            x="-31.5"
            y="-31.5"
            preserveAspectRatio="xMidYMid meet"
          />
        </g>
      ) : null}
      <text
        fill="#ffffff"
        fillOpacity="0.92"
        textAnchor="middle"
        dominantBaseline="central"
        transform={textTransform}
        style={{ fontSize: "63px", fontWeight: 700, letterSpacing: "7.56px" }}
      >
        {team.abbrev}
      </text>
    </g>
  );
}

export function NflField({ detail }: { detail: NflGameDetail }) {
  const situation = detail.situation;
  const offense = possessionTeam(detail);
  const ballFromOwn = yardsFromOwn(situation?.yardsToEndzone ?? null);
  const ballFromAway = yardsFromAway(detail, situation?.yardsToEndzone ?? null);
  const showMarkers = Boolean(
    situation && ballFromOwn != null && ballFromAway != null,
  );
  const firstDownFromAway =
    showMarkers && situation?.distance != null && ballFromAway != null
      ? offense?.id === detail.home.id
        ? Math.max(ballFromAway - situation.distance, 0)
        : Math.min(ballFromAway + situation.distance, FIELD_YARDS)
      : null;
  const lastPlay = situation?.lastPlayText ?? detail.lastPlayText;
  const caption =
    offense && situation?.downDistanceText
      ? `${offense.abbrev} ball · ${situation.downDistanceText}`
      : situation?.downDistanceText ?? null;
  const pinUrl = pinImageUrl(detail, offense);
  const losFar = ballFromAway != null ? projectYard(ballFromAway, 0) : null;
  const losNear = ballFromAway != null ? projectYard(ballFromAway, 1) : null;
  const firstFar =
    firstDownFromAway != null ? projectYard(firstDownFromAway, 0) : null;
  const firstNear =
    firstDownFromAway != null ? projectYard(firstDownFromAway, 1) : null;
  const ballPoint =
    ballFromAway != null ? projectYard(ballFromAway, 0.55) : null;
  const midfield = projectYard(50, 0.42);

  return (
    <GameSection className="!p-3" data-testid="nfl-field">
      {caption ? (
        <p className="mb-2 text-center text-[15px] font-semibold text-c3">
          {caption}
        </p>
      ) : null}
      <div className="relative">
        <svg
          viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}
          className="block h-auto w-full"
          role="img"
          aria-label={`Football field for ${detail.away.abbrev} at ${detail.home.abbrev}`}
        >
          <defs>
            <clipPath id="nfl-field-surface-clip">
              <path d={SURFACE_PATH} />
            </clipPath>
            <clipPath id="nfl-field-pin-clip">
              <circle
                cx={ballPoint?.x ?? 0}
                cy={(ballPoint?.y ?? 0) - 177}
                r="42"
              />
            </clipPath>
          </defs>
          <image
            data-testid="nfl-field-surface"
            href={nflFieldImageUrl()}
            x="-5"
            y="33"
            width="1210"
            height="377"
            preserveAspectRatio="none"
          />
          <EndZone team={detail.away} side="left" />
          <EndZone team={detail.home} side="right" />
          <g clipPath="url(#nfl-field-surface-clip)">
            {Array.from({ length: 11 }, (_, index) => {
              const yards = index * 10;
              if (yards === 50) {
                const farTop = projectYard(50, 0);
                const farGap = projectYard(50, 0.21);
                const nearGap = projectYard(50, 0.73);
                const nearBot = projectYard(50, 1);
                return (
                  <g key="yard-50">
                    <line
                      x1={farTop.x}
                      y1={farTop.y}
                      x2={farGap.x}
                      y2={farGap.y}
                      stroke="#ffffff"
                      strokeOpacity="0.51"
                      strokeWidth="6.5"
                    />
                    <line
                      x1={nearGap.x}
                      y1={nearGap.y}
                      x2={nearBot.x}
                      y2={nearBot.y}
                      stroke="#ffffff"
                      strokeOpacity="0.51"
                      strokeWidth="6.5"
                    />
                  </g>
                );
              }
              const far = projectYard(yards, 0);
              const near = projectYard(yards, 1);
              return (
                <line
                  key={`yard-${yards}`}
                  x1={far.x}
                  y1={far.y}
                  x2={near.x}
                  y2={near.y}
                  stroke="#ffffff"
                  strokeOpacity="0.51"
                  strokeWidth="6.5"
                />
              );
            })}
            {Array.from({ length: 99 }, (_, index) => {
              const yard = index + 1;
              if (yard % 10 === 0) return null;
              return [0.36, 0.61].map((hashV) => {
                const start = projectYard(yard, hashV);
                const end = projectYard(yard, hashV + 0.018);
                return (
                  <line
                    key={`hash-${yard}-${hashV}`}
                    x1={start.x}
                    y1={start.y}
                    x2={end.x}
                    y2={end.y}
                    stroke="#ffffff"
                    strokeOpacity="0.38"
                    strokeWidth="2.2"
                  />
                );
              });
            })}
            <YardNumber
              yardsFromAwayGoal={20}
              label="20"
              testId="nfl-field-yard-20-left"
              arrow="left"
            />
            <YardNumber
              yardsFromAwayGoal={50}
              label="50"
              testId="nfl-field-yard-50"
            />
            <YardNumber
              yardsFromAwayGoal={80}
              label="20"
              testId="nfl-field-yard-20-right"
              arrow="right"
            />
          </g>
          {detail.home.logoUrl ? (
            <image
              data-testid="nfl-field-midfield-logo"
              href={detail.home.logoUrl}
              x={midfield.x - 42}
              y={midfield.y - 24}
              width="84"
              height="48"
              opacity="0.9"
              preserveAspectRatio="xMidYMid meet"
            />
          ) : (
            <text
              data-testid="nfl-field-midfield-logo"
              x={midfield.x}
              y={midfield.y}
              fill="#ffffff"
              fillOpacity="0.88"
              textAnchor="middle"
              dominantBaseline="central"
              style={{ fontSize: "28px", fontWeight: 700 }}
            >
              {detail.home.abbrev}
            </text>
          )}
          <path
            d={SURFACE_PATH}
            fill="none"
            stroke="#ffffff"
            strokeOpacity="0.51"
            strokeWidth="6.5"
          />
          {showMarkers && losFar && losNear && ballPoint && ballFromOwn != null ? (
            <>
              <line
                data-testid="nfl-field-los"
                x1={losFar.x}
                y1={losFar.y}
                x2={losNear.x}
                y2={losNear.y}
                stroke="#1D9BF0"
                strokeWidth="6.5"
              />
              {firstFar && firstNear ? (
                <line
                  data-testid="nfl-field-first-down"
                  x1={firstFar.x}
                  y1={firstFar.y}
                  x2={firstNear.x}
                  y2={firstNear.y}
                  stroke="#ffd400"
                  strokeWidth="6.5"
                />
              ) : null}
              <ellipse
                data-testid="nfl-field-ball"
                data-yards-from-own={String(ballFromOwn)}
                cx={ballPoint.x}
                cy={ballPoint.y}
                rx="13.3"
                ry="7.3"
                fill={offense?.color ?? "#7c4a1e"}
              />
              <g data-testid="nfl-field-pin">
                <ellipse
                  cx={ballPoint.x}
                  cy={ballPoint.y}
                  rx="30"
                  ry="16.6"
                  fill="#000000"
                  fillOpacity="0.25"
                />
                <line
                  x1={ballPoint.x}
                  y1={ballPoint.y}
                  x2={ballPoint.x}
                  y2={ballPoint.y - 137}
                  stroke="#ffffff"
                  strokeOpacity="0.9"
                  strokeWidth="3"
                />
                <circle
                  cx={ballPoint.x}
                  cy={ballPoint.y - 177}
                  r="47"
                  fill={offense?.color ?? "#111111"}
                />
                <circle
                  cx={ballPoint.x}
                  cy={ballPoint.y - 177}
                  r="44"
                  fill="#ffffff"
                />
                {pinUrl ? (
                  <image
                    href={pinUrl}
                    x={ballPoint.x - 42}
                    y={ballPoint.y - 219}
                    width="84"
                    height="84"
                    preserveAspectRatio="xMidYMid slice"
                    clipPath="url(#nfl-field-pin-clip)"
                  />
                ) : (
                  <text
                    x={ballPoint.x}
                    y={ballPoint.y - 177}
                    fill={offense?.color ?? "#111111"}
                    textAnchor="middle"
                    dominantBaseline="central"
                    style={{ fontSize: "22px", fontWeight: 700 }}
                  >
                    {offense?.abbrev ?? ""}
                  </text>
                )}
              </g>
            </>
          ) : null}
        </svg>
      </div>
      {lastPlay ? (
        <p className="mt-2 text-[14px] leading-snug text-c3">{lastPlay}</p>
      ) : null}
    </GameSection>
  );
}
