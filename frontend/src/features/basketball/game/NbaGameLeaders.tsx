import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { NBA_BOARD } from "./nbaGameLayout";
import type { GameDetail, GameDetailGameLeaderCard } from "../lib/types";
import { displayLastName } from "@/shared/lib/playerLastName";
import { PlayerNameText } from "./stats/openPlayer";
import { slabInk } from "./WnbaPlayFeed";

function GameLeaderHeadshot({ card }: { card: GameDetailGameLeaderCard }) {
  const [imgFailed, setImgFailed] = useState(false);
  const showImg = Boolean(card.headshotUrl) && !imgFailed;
  const initial = (displayLastName(card.lastName, card.name).trim()[0] ?? "?").toUpperCase();

  return (
    <div
      data-testid={`nba-game-leader-photo-${card.key}`}
      className="flex min-h-0 w-full items-end justify-center"
    >
      {showImg ? (
        <img
          src={card.headshotUrl!}
          alt=""
          data-testid={`nba-game-leader-headshot-${card.key}`}
          className="h-full w-full object-cover object-bottom"
          onError={() => setImgFailed(true)}
        />
      ) : (
        <span
          data-testid={`nba-game-leader-headshot-fallback-${card.key}`}
          className="flex h-full w-full items-end justify-center pb-2 text-2xl font-semibold text-c3"
        >
          {initial}
        </span>
      )}
    </div>
  );
}

export function NbaGameLeaders({ detail }: { detail: GameDetail }) {
  const payload = detail.gameLeaders;
  if (!payload?.leaders.length) return null;

  return (
    <GameSection data-testid="nba-game-leaders" className={`w-full ${NBA_BOARD}`}>
      <h2 className="text-center font-semibold text-c3">Game Leaders</h2>
      <div className="mt-3 grid grid-cols-3 gap-2">
        {payload.leaders.map((card) => {
          const team = card.side === "away" ? detail.away : detail.home;
          const ink = slabInk(team.color);
          const lastName = displayLastName(card.lastName, card.name);
          return (
            <div
              key={card.key}
              data-testid={`nba-game-leader-card-${card.key}`}
              className="grid min-h-[220px] min-w-0 grid-rows-2 overflow-hidden rounded-[16px] border border-line text-center"
              style={{ backgroundColor: team.color }}
            >
              <div className="flex w-full min-w-0 flex-col items-center px-2 pt-2">
                <span className={`text-[14px] font-semibold tracking-wide ${ink}`}>
                  {card.label}
                </span>
                <span className={`mt-1 text-[20px] font-semibold tabular-nums ${ink}`}>
                  {card.value}
                </span>
                {card.rank != null ? (
                  <span
                    data-testid={`nba-game-leader-rank-${card.key}`}
                    className={`text-[14px] ${ink}`}
                  >
                    #{card.rank}
                  </span>
                ) : null}
                <PlayerNameText
                  name={lastName}
                  fullName={card.name}
                  title={lastName}
                  className={`mt-2 block w-full min-w-0 max-w-full truncate text-[14px] font-semibold uppercase ${ink}`}
                />
                <span
                  data-testid={`nba-game-leader-team-${card.key}`}
                  className={`text-[12px] font-semibold uppercase tracking-wide ${ink}`}
                >
                  {card.teamAbbrev}
                </span>
              </div>
              <GameLeaderHeadshot card={card} />
            </div>
          );
        })}
      </div>
    </GameSection>
  );
}
