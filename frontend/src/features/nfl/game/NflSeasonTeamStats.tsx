import { GameSection } from "@/shared/ui/GameSection";
import { NFL_BOARD_FLUSH } from "./nflGameLayout";
import type {
  NflGameDetail,
  NflGameDetailTeam,
  NflSeasonTeamStatLine,
} from "./types";

type TeamSide = "away" | "home";
type StatValueKey =
  | "pts"
  | "ypg"
  | "passYpg"
  | "rushYpg"
  | "ptsAllowed"
  | "ypgAllowed"
  | "passYpgAllowed"
  | "rushYpgAllowed";

const STAT_DEFINITIONS: Array<{
  key: StatValueKey;
  label: string;
  lowerIsBetter?: boolean;
}> = [
  { key: "pts", label: "PTS" },
  { key: "ypg", label: "YDS" },
  { key: "passYpg", label: "PASS" },
  { key: "rushYpg", label: "RUSH" },
  { key: "ptsAllowed", label: "PTS A", lowerIsBetter: true },
  { key: "ypgAllowed", label: "YDS A", lowerIsBetter: true },
  { key: "passYpgAllowed", label: "PASS A", lowerIsBetter: true },
  { key: "rushYpgAllowed", label: "RUSH A", lowerIsBetter: true },
];

const RANK_KEY: Record<StatValueKey, keyof NflSeasonTeamStatLine> = {
  pts: "ptsRank",
  ypg: "ypgRank",
  passYpg: "passYpgRank",
  rushYpg: "rushYpgRank",
  ptsAllowed: "ptsAllowedRank",
  ypgAllowed: "ypgAllowedRank",
  passYpgAllowed: "passYpgAllowedRank",
  rushYpgAllowed: "rushYpgAllowedRank",
};

function numericValue(value: number | null): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function leader(
  away: number | null,
  home: number | null,
  lowerIsBetter: boolean,
): TeamSide | null {
  const awayValue = numericValue(away);
  const homeValue = numericValue(home);
  if (awayValue === null || homeValue === null || awayValue === homeValue) {
    return null;
  }
  const awayWins = lowerIsBetter ? awayValue < homeValue : awayValue > homeValue;
  return awayWins ? "away" : "home";
}

function TeamMark({
  team,
  align,
}: {
  team: NflGameDetailTeam;
  align: "left" | "right";
}) {
  return (
    <div
      className={`flex items-center gap-1.5 ${
        align === "right" ? "justify-end" : ""
      }`}
    >
      <span className="text-[18px] font-semibold text-c3">{team.abbrev}</span>
      {team.logoUrl ? (
        <img
          src={team.logoUrl}
          alt=""
          role="presentation"
          className="size-5 object-contain"
        />
      ) : null}
    </div>
  );
}

function formatStatDisplay(value: number | null): string {
  if (value == null || !Number.isFinite(value)) return "–";
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

function StatValue({
  side,
  value,
  rank,
  isLeader,
  color,
}: {
  side: TeamSide;
  value: number | null;
  rank: number | null;
  isLeader: boolean;
  color: string;
}) {
  return (
    <div
      className={`flex items-center gap-1.5 text-[18px] tabular-nums text-c3 ${
        side === "home" ? "justify-end" : ""
      }`}
    >
      {isLeader ? (
        <span
          className="rounded-full px-2.5 py-0.5 text-c3"
          style={{ backgroundColor: color }}
        >
          {formatStatDisplay(value)}
        </span>
      ) : (
        <span>{formatStatDisplay(value)}</span>
      )}
      {rank != null ? (
        <span className="text-[14px] text-c3">{`#${rank}`}</span>
      ) : null}
    </div>
  );
}

export function NflSeasonTeamStats({ detail }: { detail: NflGameDetail }) {
  const seasonTeamStats = detail.seasonTeamStats;
  if (!seasonTeamStats) return null;

  return (
    <GameSection
      data-testid="nfl-season-team-stats"
      className={`w-full ${NFL_BOARD_FLUSH}`}
    >
      <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-x-3 px-[13px] py-[9px]">
        <TeamMark team={detail.away} align="left" />
        <h2 className="font-semibold text-c3">Team Stats</h2>
        <TeamMark team={detail.home} align="right" />
      </div>
      <div>
        {STAT_DEFINITIONS.map((stat) => {
          const awayValue = seasonTeamStats.away[stat.key] ?? null;
          const homeValue = seasonTeamStats.home[stat.key] ?? null;
          const winningSide = leader(
            awayValue,
            homeValue,
            Boolean(stat.lowerIsBetter),
          );
          return (
            <div
              key={stat.key}
              className="grid grid-cols-[1fr_auto_1fr] items-center gap-x-3 border-b border-line px-[13px] py-2 last:border-b-0"
            >
              <StatValue
                side="away"
                value={awayValue}
                rank={
                  typeof seasonTeamStats.away[RANK_KEY[stat.key]] === "number"
                    ? (seasonTeamStats.away[RANK_KEY[stat.key]] as number)
                    : null
                }
                isLeader={winningSide === "away"}
                color={detail.away.color}
              />
              <span className="min-w-[4.5rem] text-center text-[18px] font-medium tracking-wide text-c3">
                {stat.label}
              </span>
              <StatValue
                side="home"
                value={homeValue}
                rank={
                  typeof seasonTeamStats.home[RANK_KEY[stat.key]] === "number"
                    ? (seasonTeamStats.home[RANK_KEY[stat.key]] as number)
                    : null
                }
                isLeader={winningSide === "home"}
                color={detail.home.color}
              />
            </div>
          );
        })}
      </div>
    </GameSection>
  );
}
