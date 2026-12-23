import { useState } from "react";
import type { GameDetail, GameDetailBoxScorePlayer, GameDetailTeam } from "../lib/types";
import { GameSection } from "@/shared/ui/GameSection";
import { NBA_BOARD_FLUSH } from "./nbaGameLayout";
import { nbaTeamName } from "../league/nbaTeamNames";
import { wnbaTeamName } from "../league/wnbaTeamNames";
import { PlayerNameButton } from "./stats/openPlayer";

function TeamLogo({
  team,
  className,
  fallback = false,
}: {
  team: GameDetailTeam;
  className: string;
  fallback?: boolean;
}) {
  const [logoFailed, setLogoFailed] = useState(false);
  if (!team.logoUrl || logoFailed) {
    return fallback ? <>{team.name}</> : null;
  }
  return (
    <img
      src={team.logoUrl}
      alt={team.name}
      className={className}
      onError={() => setLogoFailed(true)}
    />
  );
}

function PlayerStatRows({
  player,
  columns,
}: {
  player: GameDetailBoxScorePlayer;
  columns: string[];
}) {
  return (
    <tr className="border-b border-line text-[18px]">
      <th className="sticky left-0 bg-c2 py-1.5 pr-4 text-left font-medium" scope="row">
        <PlayerNameButton name={player.name} />
      </th>
      {player.values.map((value, index) => (
        <td
          key={`${player.name}-${columns[index] ?? index}`}
                    className="whitespace-nowrap px-1 py-1.5 text-right tabular-nums text-c3"
        >
          {value}
        </td>
      ))}
    </tr>
  );
}

function StatGroup({
  label,
  players,
  columns,
}: {
  label: string;
  players: GameDetailBoxScorePlayer[];
  columns: string[];
}) {
  if (players.length === 0) return null;
  return (
    <>
      <tr>
        <th
          colSpan={columns.length + 1}
          className="py-1.5 text-left text-[13px] font-medium uppercase tracking-wide text-c3"
          scope="colgroup"
        >
          {label}
        </th>
      </tr>
      {players.map((player) => (
        <PlayerStatRows
          key={player.playerKey || player.name}
          player={player}
          columns={columns}
        />
      ))}
    </>
  );
}

function NbaTeamBox({
  side,
  team,
  players,
  columns,
  totals,
  visible,
  league,
}: {
  side: "away" | "home";
  team: GameDetailTeam;
  players: GameDetailBoxScorePlayer[];
  columns: string[];
  totals: string[] | null | undefined;
  visible: boolean;
  league: "nba" | "wnba";
}) {
  const played = players.filter((player) => !player.didNotPlay);
  const starters = played.filter((player) => player.starter);
  const bench = played.filter((player) => !player.starter);
  const dnp = players.filter((player) => player.didNotPlay);
  return (
    <GameSection
      data-testid={`${league}-box-team-${side}`}
      className={`${NBA_BOARD_FLUSH} ${visible ? "" : "hidden"}`}
    >
      <div className="flex items-center gap-2 px-[13px] py-[9px] text-[18px]">
        <TeamLogo team={team} className="size-6 object-contain" />
        <span className="font-medium text-c3">{team.name}</span>
      </div>
      <div className="overflow-x-auto px-[13px] pb-[9px]">
        <table className="w-max min-w-full border-collapse text-left">
          <thead>
            <tr className="border-b border-line text-[14px] tracking-wide text-c3">
              <th className="sticky left-0 bg-c2 py-1.5 pr-4 text-left font-medium" scope="col">
                Player
              </th>
              {columns.map((column) => (
                <th
                  key={column}
                  className="whitespace-nowrap px-1 py-1.5 text-right font-medium uppercase"
                  scope="col"
                >
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <StatGroup label="Starters" players={starters} columns={columns} />
            <StatGroup label="Bench" players={bench} columns={columns} />
            {totals ? (
              <tr
                data-testid={`${league}-box-totals-${side}`}
                className="border-t border-line text-[18px] font-semibold"
              >
                <th className="sticky left-0 bg-c2 py-1.5 pr-4 text-left text-c3" scope="row">
                  Total
                </th>
                {totals.map((value, index) => (
                  <td
                    key={`${side}-total-${columns[index] ?? index}`}
                    className="whitespace-nowrap px-1 py-1.5 text-right tabular-nums text-c3"
                  >
                    {value}
                  </td>
                ))}
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
      {dnp.length > 0 ? (
        <details data-testid={`${league}-box-dnp-${side}`} className="py-1.5 text-[14px] text-c3">
          <summary>
            DNP{" "}
            {dnp
              .map((player) =>
                player.dnpReason ? `${player.name} (${player.dnpReason})` : player.name,
              )
              .join(", ")}
          </summary>
        </details>
      ) : null}
    </GameSection>
  );
}

export function BoxScore({ detail }: { detail: GameDetail }) {
  const boxScore = detail.boxScore;
  const [side, setSide] = useState<"away" | "home">(
    (boxScore?.away.length ?? 0) > 0 ? "away" : "home",
  );
  if (!boxScore) {
    return null;
  }
  if (boxScore.away.length === 0 && boxScore.home.length === 0) {
    return null;
  }

  return (
    <div
      data-testid={`${detail.league}-box-score`}
      className="space-y-3 [column-span:all]"
    >
      <div className="flex justify-center">
        <div role="group" aria-label="Box score team" className="flex rounded-full bg-c2 p-1">
          {(["away", "home"] as const).map((id) => {
            const team = id === "away" ? detail.away : detail.home;
            const players = id === "away" ? boxScore.away : boxScore.home;
            if (players.length === 0) return null;
            const selected = side === id;
            const label =
              detail.league === "nba"
                ? nbaTeamName(team.abbrev, team.name)
                : wnbaTeamName(team.abbrev, team.name);
            return (
              <button
                key={id}
                type="button"
                aria-pressed={selected}
                className={`rounded-full px-3 py-1.5 text-[14px] font-semibold transition-colors ${
                  selected ? "bg-[var(--white)] text-c1" : "text-c3 hover:text-c4"
                }`}
                onClick={() => setSide(id)}
              >
                {label}
              </button>
            );
          })}
        </div>
      </div>
      <div className="space-y-4">
        {boxScore.away.length > 0 ? (
          <NbaTeamBox
            side="away"
            team={detail.away}
            players={boxScore.away}
            columns={boxScore.columns}
            totals={boxScore.awayTotals}
            visible={side === "away"}
            league={detail.league}
          />
        ) : null}
        {boxScore.home.length > 0 ? (
          <NbaTeamBox
            side="home"
            team={detail.home}
            players={boxScore.home}
            columns={boxScore.columns}
            totals={boxScore.homeTotals}
            visible={side === "home"}
            league={detail.league}
          />
        ) : null}
      </div>
    </div>
  );
}
