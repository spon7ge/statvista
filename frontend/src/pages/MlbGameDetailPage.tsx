import { Link, useParams } from "react-router-dom";
import { CHROME_GAMES_MAIN, CHROME_PAGE_X } from "@/app/layouts/chrome";
import { GamesPageFrame } from "@/app/layouts/GamesPageFrame";
import { useMlbGameDetail } from "@/features/mlb/hooks/useMlbGameDetail";
import { mapMlbGameDetail } from "@/features/mlb/lib/mapMlbGameDetail";
import { MlbFinalCenter } from "@/features/mlb/game/MlbFinalCenter";
import { MlbLiveCenter } from "@/features/mlb/game/MlbLiveCenter";
import { MlbPregameCenter } from "@/features/mlb/game/MlbPregameCenter";
import { MlbOpenPlayerProvider } from "@/features/mlb/player/openPlayer";
import {
  MLB_BOARD,
  MLB_BOARDS,
  MLB_GAME_WRAP,
  MLB_HEADER_BANNER,
  MLB_HEADER_TABS,
  MLB_HEADER_TOP,
} from "@/features/mlb/game/mlbGameLayout";
import type { MlbGameDetailView } from "@/features/mlb/lib/types";
import { GAME_SECTION_SURFACE } from "@/shared/ui/GameSection";

const PAGE_SHELL = `w-full space-y-[13px] py-6 ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;
const PAGE_EMPTY = `w-full space-y-3 py-10 text-center ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;

function BackLink() {
  return (
    <Link
      to="/mlb/matchups"
      className="inline-flex items-center gap-1 text-sm font-medium text-c3 no-underline transition-colors hover:text-c4"
    >
      ← Back
    </Link>
  );
}

function MlbGameDetailSkeleton() {
  return (
    <div className={PAGE_SHELL} aria-hidden>
      <div className={MLB_GAME_WRAP}>
        <div className={MLB_HEADER_TOP}>
          <span className="shell-box block h-4 w-24 animate-pulse" />
        </div>
        <div className={MLB_HEADER_BANNER}>
          <span className="shell-box block h-full w-full animate-pulse" />
        </div>
        <div className={MLB_HEADER_TABS}>
          <span className="mx-auto my-[13px] block h-6 w-40 animate-pulse" />
        </div>
        <div className={MLB_BOARDS}>
          <span className={`${MLB_BOARD} block h-80 animate-pulse`} />
          <span className={`${MLB_BOARD} block h-80 animate-pulse`} />
        </div>
      </div>
    </div>
  );
}

function UnableToLoadMlbGame() {
  return (
    <div className={PAGE_EMPTY}>
      <p className="text-sm text-c3">Unable to load game</p>
      <BackLink />
    </div>
  );
}

function CompactMlbHeader({ detail }: { detail: MlbGameDetailView }) {
  return (
    <div className={GAME_SECTION_SURFACE}>
      <div className="flex items-center justify-between gap-3 text-xs text-c3">
        <span>{detail.statusLabel}</span>
        {detail.venue ? <span>{detail.venue}</span> : null}
      </div>
      <div className="mt-3 space-y-2">
        {[detail.away, detail.home].map((team) => (
          <div
            key={team.id}
            className="flex items-center justify-between gap-3 text-sm"
          >
            <span style={{ color: team.color }} className="font-medium">
              {team.name}
            </span>
            <span className="text-c3 tabular-nums">
              {team.score ?? "—"}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function MlbGameDetailPage() {
  const { gamePk } = useParams<{ gamePk: string }>();
  const { data, isLoading, hasNeverLoaded } = useMlbGameDetail(gamePk);

  if (hasNeverLoaded) {
    return (
      <GamesPageFrame>
        <UnableToLoadMlbGame />
      </GamesPageFrame>
    );
  }

  if (isLoading && !data) {
    return (
      <GamesPageFrame>
        <MlbGameDetailSkeleton />
      </GamesPageFrame>
    );
  }

  if (!data) {
    return (
      <GamesPageFrame>
        <UnableToLoadMlbGame />
      </GamesPageFrame>
    );
  }

  const detail = mapMlbGameDetail(data);

  const body =
    detail.status === "scheduled" ? (
      <MlbPregameCenter detail={detail} />
    ) : detail.status === "halftime" ? (
      <>
        <CompactMlbHeader detail={detail} />
        <p className="text-sm text-c3">Not live yet</p>
      </>
    ) : detail.status === "final" ? (
      <MlbFinalCenter detail={detail} />
    ) : (
      <MlbLiveCenter detail={detail} />
    );

  return (
    <MlbOpenPlayerProvider>
      <GamesPageFrame>
        <div className={PAGE_SHELL}>
          <BackLink />
          {body}
        </div>
      </GamesPageFrame>
    </MlbOpenPlayerProvider>
  );
}
