import { GameSection } from "@/shared/ui/GameSection";
import { slabInk } from "@/features/basketball/game/WnbaPlayFeed";
import { NFL_BOARD_FLUSH } from "./nflGameLayout";
import type { NflGameDetail, NflGameDetailTeam, NflGameDetailTeamStat } from "./types";

type TeamSide = "away" | "home";

const HIGHER_BETTER = new Set(["first_downs", "total_yards", "passing", "rushing"]);
const LOWER_BETTER = new Set(["turnovers"]);

function parseNumeric(value: string): number | null {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function leader(
  stat: NflGameDetailTeamStat,
): TeamSide | null {
  const away = parseNumeric(stat.awayValue);
  const home = parseNumeric(stat.homeValue);
  if (away == null || home == null || away === home) return null;
  if (HIGHER_BETTER.has(stat.key)) return away > home ? "away" : "home";
  if (LOWER_BETTER.has(stat.key)) return away < home ? "away" : "home";
  return null;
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
          className="size-6 object-contain"
        />
      ) : null}
    </div>
  );
}

function StatValue({
  side,
  value,
  isLeader,
  color,
  label,
}: {
  side: TeamSide;
  value: string;
  isLeader: boolean;
  color: string;
  label: string;
}) {
  return (
    <div
      className={`flex items-center text-[18px] tabular-nums text-c3 ${
        side === "home" ? "justify-end" : ""
      }`}
    >
      {isLeader ? (
        <span
          aria-label={`${label} ${side} leader`}
          className={`rounded-full px-2.5 py-0.5 ${slabInk(color)}`}
          style={{ backgroundColor: color }}
        >
          {value}
        </span>
      ) : (
        <span>{value}</span>
      )}
    </div>
  );
}

export function NflTeamStatsCard({ detail }: { detail: NflGameDetail }) {
  if (!detail.teamStats.length) return null;

  return (
    <GameSection data-testid="nfl-team-stats-card" className={NFL_BOARD_FLUSH}>
      <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-x-3 px-[13px] py-[9px]">
        <TeamMark team={detail.away} align="left" />
        <h2 className="font-semibold text-c3">Team Stats</h2>
        <TeamMark team={detail.home} align="right" />
      </div>
      <div>
        {detail.teamStats.map((stat) => {
          const winningSide = leader(stat);
          return (
            <div
              key={stat.key}
              className="grid grid-cols-[1fr_auto_1fr] items-center gap-x-3 border-b border-line px-[13px] py-2 last:border-b-0"
            >
              <StatValue
                side="away"
                value={stat.awayValue}
                isLeader={winningSide === "away"}
                color={detail.away.color}
                label={stat.label}
              />
              <span className="min-w-[2.5rem] text-center text-[18px] font-medium tracking-wide text-c3">
                {stat.label}
              </span>
              <StatValue
                side="home"
                value={stat.homeValue}
                isLeader={winningSide === "home"}
                color={detail.home.color}
                label={stat.label}
              />
            </div>
          );
        })}
      </div>
    </GameSection>
  );
}
