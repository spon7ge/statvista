import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { MLB_BOARD } from "./mlbGameLayout";
import { mlbTeamLogoUrl } from "../league/mlbTeamLogos";
import type { MlbGameDetailView } from "../lib/types";
import { MlbPlayerNameText } from "@/features/mlb/player/openPlayer";

function PotgHeadshot({
  url,
  lastName,
}: {
  url: string | null;
  lastName: string;
}) {
  const [failed, setFailed] = useState(false);
  const show = Boolean(url) && !failed;
  const initial = (lastName.trim()[0] ?? "?").toUpperCase();
  if (show) {
    return (
      <img
        src={url!}
        alt=""
        data-testid="mlb-player-of-the-game-headshot"
        className="h-28 w-auto object-contain object-bottom"
        onError={() => setFailed(true)}
      />
    );
  }
  return (
    <span
      data-testid="mlb-player-of-the-game-headshot-fallback"
      className="flex h-28 items-center justify-center text-2xl font-semibold text-c3"
    >
      {initial}
    </span>
  );
}

function resolvePotgTeamLogo(
  detail: MlbGameDetailView,
  teamAbbrev: string,
): string | null {
  const key = teamAbbrev.trim().toUpperCase();
  for (const team of [detail.away, detail.home]) {
    if (team.abbrev.trim().toUpperCase() === key) {
      return team.logoUrl ?? mlbTeamLogoUrl(team.abbrev);
    }
  }
  return mlbTeamLogoUrl(teamAbbrev);
}

export function MlbPlayerOfTheGame({ detail }: { detail: MlbGameDetailView }) {
  const potg = detail.playerOfTheGame;
  if (!potg) return null;
  const statLine = potg.stats.map((s) => s.value).filter(Boolean).join(" · ");
  const teamLogoUrl = potg.teamAbbrev
    ? resolvePotgTeamLogo(detail, potg.teamAbbrev)
    : null;

  return (
    <GameSection data-testid="mlb-player-of-the-game" className={`w-full ${MLB_BOARD}`}>
      <div className="flex flex-col items-center gap-1 text-center">
        <PotgHeadshot url={potg.headshotUrl} lastName={potg.lastName} />
        <div className="inline-block border-2 border-c4 px-3 py-1 text-[12px] font-extrabold tracking-wide text-c3">
          PLAYER OF THE GAME
        </div>
        <div className="text-[18px] font-semibold text-c3">
          <MlbPlayerNameText name={potg.fullName} />
        </div>
        {potg.teamAbbrev ? (
          <div className="flex items-center justify-center gap-1.5 text-[14px] text-c3">
            <span>{potg.teamAbbrev}</span>
            {teamLogoUrl ? (
              <img
                src={teamLogoUrl}
                alt=""
                role="presentation"
                data-testid="mlb-player-of-the-game-team-logo"
                className="size-5 object-contain"
              />
            ) : null}
          </div>
        ) : null}
        {statLine ? (
          <div
            data-testid="mlb-player-of-the-game-stats"
            className="text-[15px] text-c3"
          >
            {statLine}
          </div>
        ) : null}
      </div>
    </GameSection>
  );
}
