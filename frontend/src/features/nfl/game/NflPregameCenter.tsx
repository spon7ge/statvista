import { useNflOdds } from "@/features/nfl/hooks/useNflOdds";
import { useNflTeamPreview } from "@/features/nfl/hooks/useNflTeamPreview";
import { collectNflOddsBookBoards } from "../lib/nflOddsBoard";
import type { NflGameDetail } from "./types";
import { NflGameInfo } from "./NflGameInfo";
import { NflGameLeaders } from "./NflGameLeaders";
import { NflGameOddsBoard } from "./NflGameOddsBoard";
import { NflInjuryReport } from "./NflInjuryReport";
import { NflMatchupPrediction } from "./NflMatchupPrediction";
import { NflPregameBroadcastHeader } from "./NflPregameBroadcastHeader";
import { NflProjectedStarters } from "./NflProjectedStarters";
import { NflSeasonTeamStats } from "./NflSeasonTeamStats";
import { NflTeamPreview } from "./NflTeamPreview";
import { NFL_BOARD, NFL_BOARDS, NFL_STACK } from "./nflGameLayout";
import { nflTeamName } from "../league/nflTeamNames";
import { useGameTab } from "@/features/basketball/game/stats/GameTabs";

export function NflPregameCenter({ detail }: { detail: NflGameDetail }) {
  const { tabs, active, select } = useGameTab(detail.status, {
    away: nflTeamName(detail.away.abbrev, detail.away.name),
    home: nflTeamName(detail.home.abbrev, detail.home.name),
  });
  const oddsQuery = useNflOdds();
  const boards = collectNflOddsBookBoards(
    oddsQuery.data,
    detail.away.abbrev,
    detail.home.abbrev,
  );
  const awayPreview = useNflTeamPreview({
    espnEventId: detail.espnEventId,
    side: "away",
    enabled: active === "away",
  });
  const homePreview = useNflTeamPreview({
    espnEventId: detail.espnEventId,
    side: "home",
    enabled: active === "home",
  });
  const teamPreviewQuery = active === "home" ? homePreview : awayPreview;

  return (
    <>
      <NflPregameBroadcastHeader
        detail={detail}
        tabs={tabs}
        activeTab={active}
        onTabChange={select}
      />
      <div
        id={`nfl-pregame-${active}-panel`}
        role="tabpanel"
        aria-labelledby={`nfl-pregame-${active}-tab`}
        data-testid="nfl-game-boards"
        className={
          active === "away" || active === "home" ? NFL_STACK : NFL_BOARDS
        }
      >
        {active === "away" || active === "home" ? (
          <NflTeamPreview
            data={teamPreviewQuery.data ?? null}
            isPending={teamPreviewQuery.isPending}
            error={
              teamPreviewQuery.isError ? "Failed to load team preview" : null
            }
          />
        ) : (
          <>
            <NflProjectedStarters detail={detail} />
            <NflGameLeaders detail={detail} />
            <NflSeasonTeamStats detail={detail} />
            <NflGameInfo detail={detail} className={NFL_BOARD} />
            <NflGameOddsBoard
              detail={detail}
              boards={boards}
              isPending={oddsQuery.isPending}
            />
            <NflMatchupPrediction detail={detail} />
            <NflInjuryReport detail={detail} />
          </>
        )}
      </div>
    </>
  );
}
