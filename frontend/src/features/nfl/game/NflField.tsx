import { GameSection } from "@/shared/ui/GameSection";
import type { NflGameDetail, NflGameDetailTeam } from "./types";

const END_ZONE = 10;
const FIELD_YARDS = 100;

function possessionTeam(
  detail: NflGameDetail,
): NflGameDetailTeam | null {
  const id = detail.situation?.possessionTeamId;
  if (id === detail.away.id) return detail.away;
  if (id === detail.home.id) return detail.home;
  return null;
}

function yardsFromOwn(yardsToEndzone: number | null): number | null {
  if (yardsToEndzone == null) return null;
  return Math.min(Math.max(FIELD_YARDS - yardsToEndzone, 0), FIELD_YARDS);
}

function fieldX(yards: number): number {
  return END_ZONE + yards;
}

export function NflField({ detail }: { detail: NflGameDetail }) {
  const situation = detail.situation;
  const offense = possessionTeam(detail);
  const defense =
    offense?.id === detail.away.id
      ? detail.home
      : offense?.id === detail.home.id
        ? detail.away
        : detail.home;
  const leftTeam = offense ?? detail.away;
  const rightTeam = offense ? defense : detail.home;
  const ballYards = yardsFromOwn(situation?.yardsToEndzone ?? null);
  const showMarkers = Boolean(situation && ballYards != null);
  const firstDownYards =
    showMarkers && situation?.distance != null && ballYards != null
      ? Math.min(ballYards + situation.distance, FIELD_YARDS)
      : null;
  const lastPlay = situation?.lastPlayText ?? detail.lastPlayText;
  const caption =
    offense && situation?.downDistanceText
      ? `${offense.abbrev} ball · ${situation.downDistanceText}`
      : situation?.downDistanceText ?? null;

  return (
    <GameSection className="!p-3" data-testid="nfl-field">
      {caption ? (
        <p className="mb-2 text-center text-[15px] font-semibold text-c3">
          {caption}
        </p>
      ) : null}
      <div className="relative overflow-hidden rounded">
        <svg
          viewBox="0 0 120 54"
          className="block h-auto w-full"
          role="img"
          aria-label="Field situation"
        >
          <rect x="0" y="0" width="120" height="54" fill="#1f7a3a" />
          <g data-testid="nfl-field-endzone-left">
            <rect
              x="0"
              y="0"
              width={END_ZONE}
              height="54"
              fill={leftTeam.color}
            />
            <text
              x="5"
              y="28"
              fill="#ffffff"
              textAnchor="middle"
              dominantBaseline="middle"
              transform="rotate(-90 5 28)"
              style={{ fontSize: "5px", fontWeight: 700 }}
            >
              {leftTeam.abbrev}
            </text>
          </g>
          <g data-testid="nfl-field-endzone-right">
            <rect
              x={END_ZONE + FIELD_YARDS}
              y="0"
              width={END_ZONE}
              height="54"
              fill={rightTeam.color}
            />
            <text
              x="115"
              y="28"
              fill="#ffffff"
              textAnchor="middle"
              dominantBaseline="middle"
              transform="rotate(90 115 28)"
              style={{ fontSize: "5px", fontWeight: 700 }}
            >
              {rightTeam.abbrev}
            </text>
          </g>
          {Array.from({ length: 11 }, (_, index) => {
            const x = fieldX(index * 10);
            return (
              <line
                key={`yard-${index}`}
                x1={x}
                x2={x}
                y1="0"
                y2="54"
                stroke="rgba(255,255,255,0.55)"
                strokeWidth="0.4"
              />
            );
          })}
          {Array.from({ length: 99 }, (_, index) => {
            const yard = index + 1;
            if (yard % 10 === 0) return null;
            const x = fieldX(yard);
            return (
              <g key={`hash-${yard}`}>
                <line
                  x1={x}
                  x2={x}
                  y1="18"
                  y2="20"
                  stroke="rgba(255,255,255,0.45)"
                  strokeWidth="0.25"
                />
                <line
                  x1={x}
                  x2={x}
                  y1="34"
                  y2="36"
                  stroke="rgba(255,255,255,0.45)"
                  strokeWidth="0.25"
                />
              </g>
            );
          })}
          {showMarkers && ballYards != null ? (
            <>
              <line
                data-testid="nfl-field-los"
                x1={fieldX(ballYards)}
                x2={fieldX(ballYards)}
                y1="0"
                y2="54"
                stroke="#3b82f6"
                strokeWidth="0.7"
              />
              {firstDownYards != null ? (
                <line
                  data-testid="nfl-field-first-down"
                  x1={fieldX(firstDownYards)}
                  x2={fieldX(firstDownYards)}
                  y1="0"
                  y2="54"
                  stroke="#facc15"
                  strokeWidth="0.7"
                />
              ) : null}
              <ellipse
                data-testid="nfl-field-ball"
                data-yards-from-own={String(ballYards)}
                cx={fieldX(ballYards)}
                cy="27"
                rx="1.6"
                ry="1.1"
                fill="#7c4a1e"
                stroke="#f5e6c8"
                strokeWidth="0.25"
              />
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
