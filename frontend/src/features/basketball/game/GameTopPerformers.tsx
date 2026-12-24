import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { nbaBoardClass } from "./nbaGameLayout";
import type { GameDetail } from "../lib/types";
import { selectTopPerformers, type TopPerformerCard } from "./selectTopPerformers";
import { slabInk } from "./WnbaPlayFeed";
import { PlayerNameText } from "./stats/openPlayer";

function PerformerHeadshot({
  card,
  testIdPrefix,
}: {
  card: TopPerformerCard;
  testIdPrefix: string;
}) {
  const [imgFailed, setImgFailed] = useState(false);
  const showImg = Boolean(card.headshotUrl) && !imgFailed;
  const initial = (card.lastName.trim()[0] ?? "?").toUpperCase();

  if (showImg) {
    return (
      <img
        src={card.headshotUrl!}
        alt=""
        data-testid={`${testIdPrefix}-headshot-${card.key}`}
        className="mt-2 size-14 rounded-full bg-c2 object-cover"
        onError={() => setImgFailed(true)}
      />
    );
  }
  return (
    <span
      data-testid={`${testIdPrefix}-headshot-fallback-${card.key}`}
      className="mt-2 flex size-14 items-center justify-center rounded-full bg-c2 text-lg font-semibold text-c3"
    >
      {initial}
    </span>
  );
}

export function TopPerformers({ detail }: { detail: GameDetail }) {
  const cards = selectTopPerformers(detail);
  if (!cards.length) return null;

  const testIdPrefix = `${detail.league}-top-performer`;

  return (
    <GameSection
      data-testid={`${detail.league}-top-performers`}
      className={`w-full ${nbaBoardClass(detail.league, false, "!p-3")}`}
    >
      <h2 className="text-center font-semibold text-c3">Top Performers</h2>
      <div className="mt-3 grid grid-cols-3 gap-2">
        {cards.map((card) => {
          const team = card.side === "away" ? detail.away : detail.home;
          const ink = slabInk(team.color);
          return (
            <div
              key={card.key}
              data-testid={`${testIdPrefix}-card-${card.key}`}
              className="flex min-w-0 flex-col items-center rounded p-2 text-center"
              style={{ backgroundColor: team.color }}
            >
              <span className={`text-[14px] font-semibold tracking-wide ${ink}`}>
                {card.label}
              </span>
              <span className={`mt-1 text-[20px] font-semibold tabular-nums ${ink}`}>
                {card.value}
              </span>
              <PlayerNameText
                name={card.lastName}
                fullName={card.fullName}
                title={card.lastName}
                className={`mt-2 block w-full truncate text-[14px] font-semibold uppercase ${ink}`}
              />
              <span
                data-testid={`${testIdPrefix}-team-${card.key}`}
                className={`text-[12px] font-semibold uppercase tracking-wide ${ink}`}
              >
                {team.abbrev}
              </span>
              <PerformerHeadshot card={card} testIdPrefix={testIdPrefix} />
            </div>
          );
        })}
      </div>
    </GameSection>
  );
}
