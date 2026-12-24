import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { NFL_BOARD } from "./nflGameLayout";
import type { NflGameDetail, NflGameLeaderCard } from "./types";
import { slabInk } from "@/features/basketball/game/WnbaPlayFeed";

function GameLeaderHeadshot({ card }: { card: NflGameLeaderCard }) {
  const [imgFailed, setImgFailed] = useState(false);
  const showImg = Boolean(card.headshotUrl) && !imgFailed;
  const initial = (card.lastName.trim()[0] ?? "?").toUpperCase();

  if (showImg) {
    return (
      <img
        src={card.headshotUrl!}
        alt=""
        data-testid={`nfl-game-leader-headshot-${card.key}`}
        className="mt-2 size-14 rounded-full bg-c2 object-cover"
        onError={() => setImgFailed(true)}
      />
    );
  }
  return (
    <span
      data-testid={`nfl-game-leader-headshot-fallback-${card.key}`}
      className="mt-2 flex size-14 items-center justify-center rounded-full bg-c2 text-lg font-semibold text-c3"
    >
      {initial}
    </span>
  );
}

export function NflGameLeaders({ detail }: { detail: NflGameDetail }) {
  const payload = detail.gameLeaders;
  if (!payload?.leaders.length) return null;

  return (
    <GameSection data-testid="nfl-game-leaders" className={`w-full ${NFL_BOARD}`}>
      <h2 className="text-center font-semibold text-c3">Game Leaders</h2>
      <div className="mt-3 grid grid-cols-3 gap-2">
        {payload.leaders.map((card) => {
          const team = card.side === "away" ? detail.away : detail.home;
          const ink = slabInk(team.color);
          return (
            <div
              key={card.key}
              data-testid={`nfl-game-leader-card-${card.key}`}
              className="flex min-w-0 flex-col items-center rounded p-2 text-center"
              style={{ backgroundColor: team.color }}
            >
              <span className={`text-[14px] font-semibold tracking-wide ${ink}`}>
                {card.label}
              </span>
              <span className={`mt-1 text-[20px] font-semibold tabular-nums ${ink}`}>
                {card.value}
              </span>
              {card.rank != null ? (
                <span
                  data-testid={`nfl-game-leader-rank-${card.key}`}
                  className={`text-[14px] ${ink}`}
                >
                  #{card.rank}
                </span>
              ) : null}
              <span
                className={`mt-2 block w-full truncate text-[14px] font-semibold uppercase ${ink}`}
                title={card.lastName}
              >
                {card.lastName}
              </span>
              <span className={`text-[12px] font-semibold uppercase tracking-wide ${ink}`}>
                {card.teamAbbrev}
              </span>
              <GameLeaderHeadshot card={card} />
            </div>
          );
        })}
      </div>
    </GameSection>
  );
}
