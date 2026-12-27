import { GameSection } from "@/shared/ui/GameSection";
import { NBA_BOARD_FLUSH } from "./nbaGameLayout";
import type {
  GameDetail,
  GameDetailTeam,
  GameDetailTeamStat,
} from "../lib/types";
import { slabInk } from "./WnbaPlayFeed";

type TeamSide = "away" | "home";

function leader(awayValue: number, homeValue: number): TeamSide | null {
  if (awayValue === homeValue) return null;
  return awayValue > homeValue ? "away" : "home";
}

function TeamMark({
  team,
  align,
}: {
  team: GameDetailTeam;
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

function displayValue(stat: GameDetailTeamStat, side: TeamSide): string {
  const formatted = side === "away" ? stat.awayDisplay : stat.homeDisplay;
  if (formatted) return formatted;
  return String(side === "away" ? stat.awayValue : stat.homeValue);
}

function StatRow({
  stat,
  detail,
}: {
  stat: GameDetailTeamStat;
  detail: GameDetail;
}) {
  const winningSide = leader(stat.awayValue, stat.homeValue);
  return (
    <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-x-3 border-b border-line px-[13px] py-2 last:border-b-0">
      <StatValue
        side="away"
        value={displayValue(stat, "away")}
        isLeader={winningSide === "away"}
        color={detail.away.color}
        label={stat.label}
      />
      <span className="min-w-[2.5rem] text-center text-[18px] font-medium tracking-wide text-c3">
        {stat.label}
      </span>
      <StatValue
        side="home"
        value={displayValue(stat, "home")}
        isLeader={winningSide === "home"}
        color={detail.home.color}
        label={stat.label}
      />
    </div>
  );
}

export function NbaTeamStatsCard({ detail }: { detail: GameDetail }) {
  const teamStats = detail.winProbability?.teamStats;
  if (!teamStats?.length) return null;

  return (
    <GameSection data-testid="nba-team-stats-card" className={NBA_BOARD_FLUSH}>
      <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-x-3 px-[13px] py-[9px]">
        <TeamMark team={detail.away} align="left" />
        <h2 className="font-semibold text-c3">Team Stats</h2>
        <TeamMark team={detail.home} align="right" />
      </div>
      <div>
        {teamStats.map((stat) => (
          <StatRow key={stat.key} stat={stat} detail={detail} />
        ))}
      </div>
    </GameSection>
  );
}
