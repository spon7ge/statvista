import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { MLB_BOARD, mlbSlabInk } from "./mlbGameLayout";
import { mlbTeamLogoUrl } from "../league/mlbTeamLogos";
import { displayLastName } from "@/shared/lib/playerLastName";
import { MlbPlayerNameText } from "@/features/mlb/player/openPlayer";
import type { MlbGameDetailView, MlbGameLeaderCard } from "../lib/types";

function GameLeaderHeadshot({ card }: { card: MlbGameLeaderCard }) {
  const [imgFailed, setImgFailed] = useState(false);
  const showImg = Boolean(card.headshotUrl) && !imgFailed;
  const initial = (displayLastName(card.lastName).trim()[0] ?? "?").toUpperCase();

  return (
    <div
      data-testid={`mlb-game-leader-photo-${card.key}`}
      className="flex min-h-0 w-full items-end justify-center"
    >
      {showImg ? (
        <img
          src={card.headshotUrl!}
          alt=""
          data-testid={`mlb-game-leader-headshot-${card.key}`}
          className="h-full w-full object-cover object-bottom"
          onError={() => setImgFailed(true)}
        />
      ) : (
        <span
          data-testid={`mlb-game-leader-headshot-fallback-${card.key}`}
          className="flex h-full w-full items-end justify-center pb-2 text-2xl font-semibold text-c3"
        >
          {initial}
        </span>
      )}
    </div>
  );
}

export function MlbGameLeaders({ detail }: { detail: MlbGameDetailView }) {
  const payload = detail.gameLeaders;
  if (!payload?.leaders.length) return null;

  return (
    <GameSection data-testid="mlb-game-leaders" className={`w-full ${MLB_BOARD}`}>
      <h2 className="text-center font-semibold text-c3">
        Game Leaders
      </h2>
      <div className="mt-3 grid grid-cols-3 gap-2">
        {payload.leaders.map((card) => {
          const team = card.side === "away" ? detail.away : detail.home;
          const logo = team.logoUrl ?? mlbTeamLogoUrl(team.abbrev);
          const ink = mlbSlabInk(team.color);
          const lastName = displayLastName(card.lastName);
          return (
            <div
              key={card.key}
              data-testid={`mlb-game-leader-card-${card.key}`}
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
                    data-testid={`mlb-game-leader-rank-${card.key}`}
                    className={`text-[14px] ${ink}`}
                  >{`#${card.rank}`}</span>
                ) : null}
                <div className="mt-2 flex w-full min-w-0 items-center justify-center gap-1">
                  {logo ? (
                    <img src={logo} alt="" className="size-4 shrink-0 object-contain" />
                  ) : null}
                  <MlbPlayerNameText
                    name={lastName}
                    fullName={card.name ?? lastName}
                    title={lastName}
                    className={`min-w-0 max-w-full truncate text-[14px] font-semibold uppercase ${ink}`}
                  />
                </div>
                <span
                  data-testid={`mlb-game-leader-team-${card.key}`}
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
