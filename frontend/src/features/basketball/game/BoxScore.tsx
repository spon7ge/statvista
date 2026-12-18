import { useState } from "react";
import type { GameDetail, GameDetailBoxScorePlayer, GameDetailTeam } from "../lib/types";
import { GameSection } from "@/shared/ui/GameSection";
import { PlayerNameButton } from "./stats/openPlayer";
import { boxCloseText, type ClosingOutcome } from "./stats/closingLines";

const STAT_COLS =
  "grid-cols-[minmax(8rem,1.3fr)_repeat(14,minmax(2.25rem,1fr))]";

function TeamBoxScore({
  team,
  players,
  columns,
  testId,
}: {
  team: GameDetailTeam;
  players: GameDetailBoxScorePlayer[];
  columns: string[];
  testId: string;
}) {
  return (
    <GameSection data-testid={testId} className="!p-3">
      <div className="overflow-x-auto">
        <div className="mb-2 flex items-center gap-2 text-[16px]">
          {team.logoUrl ? (
            <img src={team.logoUrl} alt="" className="size-6 object-contain" />
          ) : null}
          <span className="font-semibold" style={{ color: team.color }}>
            {team.abbrev}
          </span>
          <span className="font-medium text-c3">{team.name}</span>
        </div>

        <div
          className={`grid ${STAT_COLS} gap-x-1.5 border-b border-line pb-1.5 text-[14px] tracking-wide text-c3`}
        >
          <span>Player</span>
          {columns.map((column) => (
            <span key={column} className="text-right uppercase">
              {column}
            </span>
          ))}
        </div>

        <ul>
          {players.map((player) => (
            <li
              key={`${team.id}-${player.name}`}
              className={`grid ${STAT_COLS} gap-x-1.5 border-b border-line py-1.5 text-[16px]`}
            >
              <span className="truncate text-c3">{player.name}</span>
              {player.didNotPlay ? (
                <>
                  {columns.slice(0, -1).map((column) => (
                    <span key={column} className="text-right text-c3" />
                  ))}
                  <span className="text-right text-c3">DNP</span>
                </>
              ) : (
                player.values.map((value, index) => (
                  <span
                    key={`${player.name}-${columns[index] ?? index}`}
                    className="text-right tabular-nums text-c3"
                  >
                    {value}
                  </span>
                ))
              )}
            </li>
          ))}
        </ul>
      </div>
    </GameSection>
  );
}

function PlayerRows({
  teamId,
  players,
  columns,
  closes,
  final,
}: {
  teamId: string;
  players: GameDetailBoxScorePlayer[];
  columns: string[];
  closes?: ClosingOutcome[];
  final?: boolean;
}) {
  return (
    <>
      {players.map((player) => (
        <li
          key={`${teamId}-${player.playerKey || player.name}`}
          className={`grid ${STAT_COLS} gap-x-1.5 border-b border-line py-1.5 text-[16px]`}
        >
          <PlayerNameButton name={player.name} />
          {player.values.map((value, index) => (
            <span
              key={`${player.name}-${columns[index] ?? index}`}
              className="text-right tabular-nums text-c3"
            >
              {value}
            </span>
          ))}
          {closes ? (
            <p className="col-span-full text-[13px] text-c3" data-testid="nba-box-close">
              {boxCloseText(player.name, columns, player.values, closes, Boolean(final))}
            </p>
          ) : null}
        </li>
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
  closes,
  final,
}: {
  side: "away" | "home";
  team: GameDetailTeam;
  players: GameDetailBoxScorePlayer[];
  columns: string[];
  totals: string[] | null | undefined;
  visible: boolean;
  closes?: ClosingOutcome[];
  final?: boolean;
}) {
  const played = players.filter((player) => !player.didNotPlay);
  const starters = played.filter((player) => player.starter);
  const bench = played.filter((player) => !player.starter);
  const dnp = players.filter((player) => player.didNotPlay);
  return (
    <GameSection
      data-testid={`nba-box-team-${side}`}
      className={`!p-3 ${visible ? "block" : "hidden xl:block"}`}
    >
      <div className="overflow-x-auto">
        <div className="mb-2 flex items-center gap-2 text-[16px]">
          <span className="font-semibold" style={{ color: team.color }}>
            {team.abbrev}
          </span>
          <span className="font-medium text-c3">{team.name}</span>
        </div>
        <div
          className={`grid ${STAT_COLS} gap-x-1.5 border-b border-line pb-1.5 text-[14px] tracking-wide text-c3`}
        >
          <span>Player</span>
          {columns.map((column) => (
            <span key={column} className="text-right uppercase">
              {column}
            </span>
          ))}
        </div>
        {starters.length > 0 ? (
          <>
            <p className="py-1.5 text-[13px] font-medium uppercase tracking-wide text-c3">
              Starters
            </p>
            <ul>
              <PlayerRows teamId={team.id} players={starters} columns={columns} closes={closes} final={final} />
            </ul>
          </>
        ) : null}
        {bench.length > 0 ? (
          <>
            <p className="py-1.5 text-[13px] font-medium uppercase tracking-wide text-c3">
              Bench
            </p>
            <ul>
              <PlayerRows teamId={team.id} players={bench} columns={columns} closes={closes} final={final} />
            </ul>
          </>
        ) : null}
        {dnp.length > 0 ? (
          <details data-testid={`nba-box-dnp-${side}`} className="py-1.5 text-[14px] text-c3">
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
        {totals ? (
          <div
            data-testid={`nba-box-totals-${side}`}
            className={`grid ${STAT_COLS} gap-x-1.5 border-t border-line py-1.5 text-[16px] font-semibold`}
          >
            <span className="text-c3">Total</span>
            {totals.map((value, index) => (
              <span
                key={`${side}-total-${columns[index] ?? index}`}
                className="text-right tabular-nums text-c3"
              >
                {value}
              </span>
            ))}
          </div>
        ) : null}
      </div>
    </GameSection>
  );
}

export function BoxScore({
  detail,
  closes,
}: {
  detail: GameDetail;
  closes?: ClosingOutcome[];
}) {
  const boxScore = detail.boxScore;
  const [side, setSide] = useState<"away" | "home">("away");
  if (!boxScore) {
    return null;
  }
  if (boxScore.away.length === 0 && boxScore.home.length === 0) {
    return null;
  }

  if (detail.league === "nba") {
    return (
      <div data-testid="nba-box-score" className="space-y-3">
        <div className="flex justify-center gap-2 xl:hidden" role="group" aria-label="Box score team">
          {(["away", "home"] as const).map((id) => (
            <button
              key={id}
              type="button"
              aria-pressed={side === id}
              className={`px-3 py-1 text-sm ${side === id ? "text-c4" : "text-c3"}`}
              onClick={() => setSide(id)}
            >
              {id === "away" ? "AWY" : "HOM"}
            </button>
          ))}
        </div>
        <div className="grid gap-4 xl:grid-cols-2">
          {boxScore.away.length > 0 ? (
            <NbaTeamBox
              side="away"
              team={detail.away}
              players={boxScore.away}
              columns={boxScore.columns}
              totals={boxScore.awayTotals}
              visible={side === "away"}
              closes={closes}
              final={detail.status === "final"}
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
              closes={closes}
              final={detail.status === "final"}
            />
          ) : null}
        </div>
      </div>
    );
  }

  return (
    <div data-testid="wnba-box-score" className="space-y-4">
      {boxScore.away.length > 0 ? (
        <TeamBoxScore
          testId="wnba-box-team-away"
          team={detail.away}
          players={boxScore.away}
          columns={boxScore.columns}
        />
      ) : null}
      {boxScore.home.length > 0 ? (
        <TeamBoxScore
          testId="wnba-box-team-home"
          team={detail.home}
          players={boxScore.home}
          columns={boxScore.columns}
        />
      ) : null}
    </div>
  );
}
