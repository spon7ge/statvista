import { Link, useParams } from "react-router-dom";
import { CHROME_GAMES_MAIN, CHROME_PAGE_X } from "@/app/layouts/chrome";
import { GamesPageFrame } from "@/app/layouts/GamesPageFrame";
import { NflFinalCenter } from "@/features/nfl/game/NflFinalCenter";
import { NflLiveCenter } from "@/features/nfl/game/NflLiveCenter";
import { NflPregameCenter } from "@/features/nfl/game/NflPregameCenter";
import { NFL_GAME_WRAP } from "@/features/nfl/game/nflGameLayout";
import { mapNflGameDetail } from "@/features/nfl/game/mapNflGameDetail";
import { useNflGameDetail } from "@/features/nfl/hooks/useNflGameDetail";
import { NflOpenPlayerProvider } from "@/features/nfl/player/openPlayer";
import { GAME_SECTION_SURFACE } from "@/shared/ui/GameSection";

const PAGE_SHELL = `w-full space-y-4 py-6 ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;
const PREGAME_PAGE_SHELL = `w-full space-y-[13px] py-6 ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;
const PAGE_EMPTY = `w-full space-y-3 py-10 text-center ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;

function BackLink() {
  return (
    <Link
      to="/nfl/matchups"
      className="inline-flex items-center gap-1 text-sm font-medium text-c3 no-underline transition-colors hover:text-c4"
    >
      ← Back
    </Link>
  );
}

function Skeleton() {
  return (
    <div className={PAGE_SHELL} aria-hidden>
      <div className={GAME_SECTION_SURFACE}>
        <span className="shell-box block h-32 animate-pulse" />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <span className="shell-box h-80 animate-pulse" />
        <span className="shell-box h-80 animate-pulse" />
      </div>
    </div>
  );
}

function UnableToLoad() {
  return (
    <div className={PAGE_EMPTY}>
      <p className="text-sm text-c3">Unable to load game</p>
      <BackLink />
    </div>
  );
}

export function NflGameDetailPage() {
  const { espnEventId } = useParams<{ espnEventId: string }>();
  const { data, isLoading, hasNeverLoaded } = useNflGameDetail(espnEventId);

  if (hasNeverLoaded) {
    return (
      <GamesPageFrame>
        <UnableToLoad />
      </GamesPageFrame>
    );
  }
  if (isLoading && !data) {
    return (
      <GamesPageFrame>
        <Skeleton />
      </GamesPageFrame>
    );
  }
  if (!data) {
    return (
      <GamesPageFrame>
        <UnableToLoad />
      </GamesPageFrame>
    );
  }

  const detail = mapNflGameDetail(data);
  const isPregame = detail.status === "scheduled";
  const center = isPregame ? (
    <div data-testid="nfl-pregame-center" className={NFL_GAME_WRAP}>
      <NflPregameCenter detail={detail} />
    </div>
  ) : detail.status === "final" ? (
    <NflFinalCenter detail={detail} />
  ) : (
    <NflLiveCenter detail={detail} />
  );

  return (
    <NflOpenPlayerProvider>
      <GamesPageFrame>
        <div className={isPregame ? PREGAME_PAGE_SHELL : PAGE_SHELL}>
          <BackLink />
          {center}
        </div>
      </GamesPageFrame>
    </NflOpenPlayerProvider>
  );
}
