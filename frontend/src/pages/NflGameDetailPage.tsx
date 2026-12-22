import { Link, useParams } from "react-router-dom";
import { CHROME_GAMES_MAIN, CHROME_PAGE_X } from "@/app/layouts/chrome";
import { GamesPageFrame } from "@/app/layouts/GamesPageFrame";
import { NflLiveCenter } from "@/features/nfl/game/NflLiveCenter";
import { mapNflGameDetail } from "@/features/nfl/game/mapNflGameDetail";
import { useNflGameDetail } from "@/features/nfl/hooks/useNflGameDetail";
import { GAME_SECTION_SURFACE } from "@/shared/ui/GameSection";

const PAGE_SHELL = `w-full space-y-4 py-6 ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;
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

  return (
    <GamesPageFrame>
      <div className={PAGE_SHELL}>
        <BackLink />
        <NflLiveCenter detail={mapNflGameDetail(data)} />
      </div>
    </GamesPageFrame>
  );
}
