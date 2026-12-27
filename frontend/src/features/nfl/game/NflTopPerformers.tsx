import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { slabInk } from "@/features/basketball/game/WnbaPlayFeed";
import { NflPlayerNameText } from "@/features/nfl/player/openPlayer";
import {
  selectNflTopPerformers,
  type NflTopPerformerCard,
} from "./selectNflTopPerformers";
import { NFL_BOARD } from "./nflGameLayout";
import type { NflGameDetail } from "./types";

function PerformerHeadshot({ card }: { card: NflTopPerformerCard }) {
  const [imgFailed, setImgFailed] = useState(false);
  const showImg = Boolean(card.headshotUrl) && !imgFailed;
  const initial = (card.lastName.trim()[0] ?? "?").toUpperCase();

  return (
    <div
      data-testid={`nfl-top-performer-photo-${card.key}`}
      className="flex min-h-0 w-full items-end justify-center"
    >
      {showImg ? (
        <img
          src={card.headshotUrl!}
          alt=""
          data-testid={`nfl-top-performer-headshot-${card.key}`}
          className="h-full w-full object-cover object-bottom"
          onError={() => setImgFailed(true)}
        />
      ) : (
        <span
          data-testid={`nfl-top-performer-headshot-fallback-${card.key}`}
          className="flex h-full w-full items-end justify-center pb-2 text-2xl font-semibold text-c3"
        >
          {initial}
        </span>
      )}
    </div>
  );
}

export function NflTopPerformers({ detail }: { detail: NflGameDetail }) {
  const cards = selectNflTopPerformers(detail);
  if (!cards.length) return null;

  return (
    <GameSection data-testid="nfl-top-performers" className={`w-full ${NFL_BOARD}`}>
      <h2 className="text-center font-semibold text-c3">Top Performers</h2>
      <div className="mt-3 grid grid-cols-2 gap-2">
        {cards.map((card) => {
          const team = card.side === "away" ? detail.away : detail.home;
          const ink = slabInk(team.color);
          return (
            <div
              key={card.key}
              data-testid={`nfl-top-performer-card-${card.key}`}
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
                <NflPlayerNameText
                  name={card.lastName}
                  fullName={card.name}
                  title={card.lastName}
                  className={`mt-2 block w-full min-w-0 max-w-full truncate text-[14px] font-semibold uppercase ${ink}`}
                />
                <span
                  className={`text-[12px] font-semibold uppercase tracking-wide ${ink}`}
                >
                  {team.abbrev}
                </span>
              </div>
              <PerformerHeadshot card={card} />
            </div>
          );
        })}
      </div>
    </GameSection>
  );
}
