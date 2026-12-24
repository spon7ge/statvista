import { GameSection } from "@/shared/ui/GameSection";
import { NflPlayerNameText } from "@/features/nfl/player/openPlayer";
import { NFL_BOARD_FLUSH } from "./nflGameLayout";
import type {
  NflGameDetail,
  NflGameDetailStarter,
  NflGameDetailTeam,
} from "./types";

function StarterRow({ starter }: { starter: NflGameDetailStarter }) {
  return (
    <li className="flex items-baseline justify-between gap-3 text-sm">
      <span className="flex min-w-0 items-baseline gap-1.5 truncate">
        {starter.jersey ? (
          <span className="shrink-0 text-c3">#{starter.jersey}</span>
        ) : null}
        <NflPlayerNameText
          name={starter.name}
          className="truncate font-medium text-c3"
        />
        {starter.gtd ? (
          <span className="shrink-0 rounded-full bg-red-600 px-1.5 py-0.5 text-[12px] font-semibold uppercase leading-none tracking-wide text-c3">
            GTD
          </span>
        ) : null}
      </span>
      {starter.position ? (
        <span className="shrink-0 text-c3">{starter.position}</span>
      ) : null}
    </li>
  );
}

function StarterColumn({
  team,
  starters,
}: {
  team: NflGameDetailTeam;
  starters: NflGameDetailStarter[];
}) {
  return (
    <div>
      <h3 className="mb-3 flex items-center gap-2">
        {team.logoUrl ? (
          <img src={team.logoUrl} alt="" className="size-6 shrink-0 object-contain" />
        ) : null}
        <span className="truncate font-semibold text-c3">{team.name}</span>
      </h3>
      <ul className="space-y-2">
        {starters.map((starter) => (
          <StarterRow
            key={`${starter.jersey ?? "na"}-${starter.name}`}
            starter={starter}
          />
        ))}
      </ul>
    </div>
  );
}

export function NflProjectedStarters({ detail }: { detail: NflGameDetail }) {
  const projectedStarters = detail.projectedStarters;
  if (!projectedStarters) return null;

  return (
    <GameSection className={NFL_BOARD_FLUSH}>
      <h2 className="px-[13px] py-[9px] text-center font-semibold text-c3">
        Projected Starters
      </h2>
      <div className="grid gap-8 px-[13px] pb-[9px] md:grid-cols-2">
        <StarterColumn team={detail.away} starters={projectedStarters.away} />
        <StarterColumn team={detail.home} starters={projectedStarters.home} />
      </div>
    </GameSection>
  );
}
