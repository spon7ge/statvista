import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { slabInk } from "@/features/basketball/game/WnbaPlayFeed";
import {
  selectNflTopPerformers,
  type NflTopPerformerCard,
} from "./selectNflTopPerformers";
import type { NflGameDetail } from "./types";

function PerformerHeadshot({ card }: { card: NflTopPerformerCard }) {
  const [imgFailed, setImgFailed] = useState(false);
  const showImg = Boolean(card.headshotUrl) && !imgFailed;
  const initial = (card.lastName.trim()[0] ?? "?").toUpperCase();

  if (showImg) {
    return (
      <img
        src={card.headshotUrl!}
        alt=""
        data-testid={`nfl-top-performer-headshot-${card.key}`}
        className="mt-2 size-14 rounded-full bg-c2 object-cover"
        onError={() => setImgFailed(true)}
      />
    );
  }
  return (
    <span
      data-testid={`nfl-top-performer-headshot-fallback-${card.key}`}
      className="mt-2 flex size-14 items-center justify-center rounded-full bg-c2 text-lg font-semibold text-c3"
    >
      {initial}
    </span>
  );
}

export function NflTopPerformers({ detail }: { detail: NflGameDetail }) {
  const cards = selectNflTopPerformers(detail);
  if (!cards.length) return null;

  return (
    <GameSection data-testid="nfl-top-performers" className="w-full !p-3">
      <h2 className="text-center font-semibold text-c3">Top Performers</h2>
      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {cards.map((card) => {
          const team = card.side === "away" ? detail.away : detail.home;
          const ink = slabInk(team.color);
          return (
            <div
              key={card.key}
              data-testid={`nfl-top-performer-card-${card.key}`}
              className="flex min-w-0 flex-col items-center rounded p-2 text-center"
              style={{ backgroundColor: team.color }}
            >
              <span className={`text-[14px] font-semibold tracking-wide ${ink}`}>
                {card.label}
              </span>
              <span className={`mt-1 text-[20px] font-semibold tabular-nums ${ink}`}>
                {card.value}
              </span>
              <span
                className={`mt-2 block w-full truncate text-[14px] font-semibold uppercase ${ink}`}
                title={card.lastName}
              >
                {card.lastName}
              </span>
              <span
                className={`text-[12px] font-semibold uppercase tracking-wide ${ink}`}
              >
                {team.abbrev}
              </span>
              <PerformerHeadshot card={card} />
            </div>
          );
        })}
      </div>
    </GameSection>
  );
}
