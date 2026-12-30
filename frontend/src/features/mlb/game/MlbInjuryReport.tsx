import { GameSection } from "@/shared/ui/GameSection";
import { MLB_BOARD_FLUSH } from "./mlbGameLayout";
import type {
  MlbGameDetailTeam,
  MlbGameDetailView,
  MlbInjury,
} from "../lib/types";
import { MlbPlayerNameText } from "@/features/mlb/player/openPlayer";

type MlbInjuryReportProps = {
  detail: MlbGameDetailView;
};

function InjuryRow({ injury }: { injury: MlbInjury }) {
  return (
    <li className="text-[18px] text-c3">
      <div className="flex items-baseline gap-1.5">
        <MlbPlayerNameText name={injury.name} />
        {injury.position ? (
          <span className="text-c3">{injury.position}</span>
        ) : null}
      </div>
      <div className="mt-0.5 text-[18px]">
        <span className="font-medium text-c3">{injury.status}</span>
        {injury.detail ? (
          <span className="text-c3">{` · ${injury.detail}`}</span>
        ) : null}
      </div>
    </li>
  );
}

function InjuryColumn({
  team,
  injuries,
  showEmptyPlaceholder,
}: {
  team: MlbGameDetailTeam;
  injuries: MlbInjury[];
  showEmptyPlaceholder: boolean;
}) {
  return (
    <div>
      <h3 className="mb-2 flex items-center gap-2 font-semibold text-c3">
        {team.logoUrl ? (
          <img
            src={team.logoUrl}
            alt=""
            className="size-6 shrink-0 object-contain"
          />
        ) : null}
        <span>{team.abbrev}</span>
      </h3>
      {injuries.length > 0 ? (
        <ul className="space-y-2">
          {injuries.map((injury) => (
            <InjuryRow key={injury.name} injury={injury} />
          ))}
        </ul>
      ) : showEmptyPlaceholder ? (
        <p className="text-[18px] text-c3">None listed</p>
      ) : null}
    </div>
  );
}

export function MlbInjuryReport({ detail }: MlbInjuryReportProps) {
  const injuries = detail.injuries;

  if (!injuries) {
    return null;
  }

  const awayHasInjuries = injuries.away.length > 0;
  const homeHasInjuries = injuries.home.length > 0;
  const eitherSideHasInjuries = awayHasInjuries || homeHasInjuries;

  return (
    <GameSection
      data-testid="mlb-injury-report"
      className={`w-full ${MLB_BOARD_FLUSH}`}
    >
      <h2 className="px-[13px] py-[9px] text-center font-semibold text-c3">
        Injury report
      </h2>
      <div className="grid gap-6 px-[13px] pb-[9px] md:grid-cols-2">
        <InjuryColumn
          team={detail.away}
          injuries={injuries.away}
          showEmptyPlaceholder={eitherSideHasInjuries && !awayHasInjuries}
        />
        <InjuryColumn
          team={detail.home}
          injuries={injuries.home}
          showEmptyPlaceholder={eitherSideHasInjuries && !homeHasInjuries}
        />
      </div>
    </GameSection>
  );
}
