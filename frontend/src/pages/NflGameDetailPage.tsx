import { Link, useParams } from "react-router-dom";
import { CHROME_GAMES_MAIN, CHROME_PAGE_X } from "@/app/layouts/chrome";
import { GamesPageFrame } from "@/app/layouts/GamesPageFrame";
import { NflFinalCenter } from "@/features/nfl/game/NflFinalCenter";
import { NflLiveCenter } from "@/features/nfl/game/NflLiveCenter";
import { NflPregameCenter } from "@/features/nfl/game/NflPregameCenter";
import {
  NFL_BOARD,
  NFL_BOARDS,
  NFL_GAME_WRAP,
  NFL_HEADER_BANNER,
  NFL_HEADER_TABS,
  NFL_HEADER_TOP,
} from "@/features/nfl/game/nflGameLayout";
import { mapNflGameDetail } from "@/features/nfl/game/mapNflGameDetail";
import { useNflGameDetail } from "@/features/nfl/hooks/useNflGameDetail";
import { NflOpenPlayerProvider } from "@/features/nfl/player/openPlayer";

const PAGE_SHELL = `w-full space-y-[13px] py-6 ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;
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
      <div className={NFL_GAME_WRAP}>
        <div className={NFL_HEADER_TOP}>
          <span className="shell-box block h-4 w-24 animate-pulse" />
        </div>
        <div className={NFL_HEADER_BANNER}>
          <span className="shell-box block h-full w-full animate-pulse" />
        </div>
        <div className={NFL_HEADER_TABS}>
          <span className="mx-auto my-[13px] block h-6 w-40 animate-pulse" />
        </div>
        <div className={NFL_BOARDS}>
          <span className={`${NFL_BOARD} block h-80 animate-pulse`} />
          <span className={`${NFL_BOARD} block h-80 animate-pulse`} />
        </div>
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
  const testId =
    detail.status === "scheduled"
      ? "nfl-pregame-center"
      : detail.status === "final"
        ? "nfl-final-center"
        : "nfl-live-center";
  const center =
    detail.status === "scheduled" ? (
      <NflPregameCenter detail={detail} />
    ) : detail.status === "final" ? (
      <NflFinalCenter detail={detail} />
    ) : (
      <NflLiveCenter detail={detail} />
    );

  return (
    <NflOpenPlayerProvider>
      <GamesPageFrame>
        <div className={PAGE_SHELL}>
          <BackLink />
          <div data-testid={testId} className={NFL_GAME_WRAP}>
            {center}
          </div>
        </div>
      </GamesPageFrame>
    </NflOpenPlayerProvider>
  );
}
