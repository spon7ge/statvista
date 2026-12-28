import { GameSection } from "@/shared/ui/GameSection";
import type { MlbGameDetailTeam } from "../lib/types";
import { MLB_BOARD_FLUSH } from "./mlbGameLayout";

type TeamSide = "away" | "home";

export type MlbTeamStatsComparisonRow = {
  key: string;
  label: string;
  awayValue: string | number | null;
  homeValue: string | number | null;
  lowerIsBetter?: boolean;
  awayRank?: number | null;
  homeRank?: number | null;
};

function numericStatValue(value: string | number | null): number | null {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (value === null || value.trim() === "") return null;

  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function statLeader(
  away: string | number | null,
  home: string | number | null,
  lowerIsBetter: boolean,
): TeamSide | null {
  const awayValue = numericStatValue(away);
  const homeValue = numericStatValue(home);
  if (awayValue === null || homeValue === null || awayValue === homeValue) {
    return null;
  }

  const awayWins = lowerIsBetter
    ? awayValue < homeValue
    : awayValue > homeValue;
  return awayWins ? "away" : "home";
}

function TeamMark({
  team,
  align,
}: {
  team: MlbGameDetailTeam;
  align: "left" | "right";
}) {
  return (
    <div
      data-testid={
        align === "left"
          ? "mlb-team-stats-away-mark"
          : "mlb-team-stats-home-mark"
      }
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

function Rank({
  rank,
  statKey,
  side,
  testIdPrefix,
}: {
  rank: number | null | undefined;
  statKey: string;
  side: TeamSide;
  testIdPrefix: string;
}) {
  if (rank == null) return null;
  return (
    <span
      data-testid={`${testIdPrefix}-${statKey}-rank-${side}`}
      className="text-[14px] text-c3"
    >
      {`#${rank}`}
    </span>
  );
}

function StatValue({
  side,
  statKey,
  value,
  rank,
  isLeader,
  color,
  testIdPrefix,
}: {
  side: TeamSide;
  statKey: string;
  value: string | number | null;
  rank?: number | null;
  isLeader: boolean;
  color: string;
  testIdPrefix: string;
}) {
  const display = value ?? "–";
  return (
    <div
      className={`flex items-center gap-1.5 text-[18px] tabular-nums text-c3 ${
        side === "home" ? "justify-end" : ""
      }`}
    >
      {isLeader ? (
        <span
          aria-label={`${statKey} ${side} leader`}
          data-testid={`${testIdPrefix}-${statKey}-${side}`}
          className="rounded-full px-2.5 py-0.5 text-c3"
          style={{ backgroundColor: color }}
        >
          {display}
        </span>
      ) : (
        <span>{display}</span>
      )}
      <Rank
        rank={rank}
        statKey={statKey}
        side={side}
        testIdPrefix={testIdPrefix}
      />
    </div>
  );
}

export function MlbTeamStatsComparison({
  testId,
  leaderTestIdPrefix,
  away,
  home,
  rows,
}: {
  testId: string;
  leaderTestIdPrefix: string;
  away: MlbGameDetailTeam;
  home: MlbGameDetailTeam;
  rows: MlbTeamStatsComparisonRow[];
}) {
  return (
    <GameSection data-testid={testId} className={`w-full ${MLB_BOARD_FLUSH}`}>
      <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-x-3 px-[13px] py-[9px]">
        <TeamMark team={away} align="left" />
        <h2 className="font-semibold text-c3">Team Stats</h2>
        <TeamMark team={home} align="right" />
      </div>
      <div>
        {rows.map((stat) => {
          const winningSide = statLeader(
            stat.awayValue,
            stat.homeValue,
            Boolean(stat.lowerIsBetter),
          );

          return (
            <div
              key={stat.key}
              className="grid grid-cols-[1fr_auto_1fr] items-center gap-x-3 border-b border-line px-[13px] py-2 last:border-b-0"
            >
              <StatValue
                side="away"
                statKey={stat.key}
                value={stat.awayValue}
                rank={stat.awayRank}
                isLeader={winningSide === "away"}
                color={away.color}
                testIdPrefix={leaderTestIdPrefix}
              />
              <span className="min-w-[4.5rem] text-center text-[18px] font-medium tracking-wide text-c3">
                {stat.label}
              </span>
              <StatValue
                side="home"
                statKey={stat.key}
                value={stat.homeValue}
                rank={stat.homeRank}
                isLeader={winningSide === "home"}
                color={home.color}
                testIdPrefix={leaderTestIdPrefix}
              />
            </div>
          );
        })}
      </div>
    </GameSection>
  );
}
