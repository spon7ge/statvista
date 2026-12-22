import { Link, useParams } from "react-router-dom";
import { CHROME_GAMES_MAIN, CHROME_PAGE_X } from "@/app/layouts/chrome";
import { GamesPageFrame } from "@/app/layouts/GamesPageFrame";
import { NbaFinalCenter } from "@/features/basketball/game/NbaFinalCenter";
import { NbaLiveCenter } from "@/features/basketball/game/NbaLiveCenter";
import { NbaPregameCenter } from "@/features/basketball/game/NbaPregameCenter";
import {
  NBA_BOARD,
  NBA_BOARDS,
  NBA_GAME_WRAP,
  NBA_HEADER_BANNER,
  NBA_HEADER_TABS,
  NBA_HEADER_TOP,
} from "@/features/basketball/game/nbaGameLayout";
import { useNbaGameDetail } from "@/features/basketball/hooks/useNbaGameDetail";
import { mapGameDetail } from "@/features/basketball/lib/mapGameDetail";
import { OpenPlayerProvider } from "@/features/basketball/game/stats/openPlayer";
import { PlayerDrawer } from "@/features/basketball/game/stats/PlayerDrawer";

const PAGE_SHELL = `w-full space-y-[13px] py-6 ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;
const PAGE_EMPTY = `w-full space-y-3 py-10 text-center ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;

function BackLink() {
  return (
    <Link
      to="/nba/matchups"
      className="inline-flex items-center gap-1 text-sm font-medium text-c3 no-underline transition-colors hover:text-c4"
    >
      ← Back
    </Link>
  );
}

function Skeleton() {
  return (
    <div className={PAGE_SHELL} aria-hidden>
      <div className={NBA_GAME_WRAP}>
        <div className={NBA_HEADER_TOP}>
          <span className="shell-box block h-4 w-24 animate-pulse" />
        </div>
        <div className={NBA_HEADER_BANNER}>
          <span className="shell-box block h-full w-full animate-pulse" />
        </div>
        <div className={NBA_HEADER_TABS}>
          <span className="mx-auto my-[13px] block h-6 w-40 animate-pulse" />
        </div>
        <div className={NBA_BOARDS}>
          <span className={`${NBA_BOARD} block h-80 animate-pulse`} />
          <span className={`${NBA_BOARD} block h-80 animate-pulse`} />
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

export function NbaGameDetailPage() {
  const { espnEventId } = useParams<{ espnEventId: string }>();
  const { data, isLoading, hasNeverLoaded } =
    useNbaGameDetail(espnEventId);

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

  const detail = mapGameDetail(data);
  const testId =
    detail.status === "scheduled"
      ? "nba-pregame-center"
      : detail.status === "final"
        ? "nba-final-center"
        : "nba-live-center";
  const center =
    detail.status === "scheduled" ? (
      <NbaPregameCenter detail={detail} />
    ) : detail.status === "final" ? (
      <NbaFinalCenter detail={detail} />
    ) : (
      <NbaLiveCenter detail={detail} />
    );

  return (
    <OpenPlayerProvider>
      <GamesPageFrame>
        <div className={PAGE_SHELL}>
          <BackLink />
          <div data-testid={testId} className={NBA_GAME_WRAP}>
            {center}
          </div>
        </div>
      </GamesPageFrame>
      <PlayerDrawer />
    </OpenPlayerProvider>
  );
}
