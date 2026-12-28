import { useNbaGameLines } from "@/features/basketball/hooks/useNbaGameLines";
import { useNbaOdds } from "@/features/basketball/hooks/useNbaOdds";
import { useNbaTeamPreview } from "@/features/basketball/hooks/useNbaTeamPreview";
import { collectNbaOddsBookBoards } from "../lib/nbaOddsBoard";
import type { GameDetail } from "../lib/types";
import { InjuryReport } from "./InjuryReport";
import { NbaKalshiPrediction } from "./NbaKalshiPrediction";
import { NbaGameInfo } from "./NbaGameInfo";
import { NbaGameLeaders } from "./NbaGameLeaders";
import { NbaHotStreaks } from "./NbaHotStreaks";
import { NbaGameOddsBoard } from "./NbaGameOddsBoard";
import { NbaPregameBroadcastHeader } from "./NbaPregameBroadcastHeader";
import { NbaSeasonTeamStats } from "./NbaSeasonTeamStats";
import { NbaTeamPreview } from "./NbaTeamPreview";
import { ProjectedStarters } from "./ProjectedStarters";
import {
  NBA_PREVIEW_COLUMN,
  NBA_PREVIEW_GRID,
  NBA_STACK,
} from "./nbaGameLayout";
import { nbaTeamName } from "../league/nbaTeamNames";
import { useGameTab } from "./stats/GameTabs";

export function NbaPregameCenter({ detail }: { detail: GameDetail }) {
  const { tabs, active, select } = useGameTab(detail.status, {
    away: nbaTeamName(detail.away.abbrev, detail.away.name),
    home: nbaTeamName(detail.home.abbrev, detail.home.name),
  });
  const oddsQuery = useNbaOdds();
  const linesQuery = useNbaGameLines(detail);
  const boards = collectNbaOddsBookBoards(
    oddsQuery.data,
    detail.away.abbrev,
    detail.home.abbrev,
  );
  const awayPreview = useNbaTeamPreview({
    espnEventId: detail.espnEventId,
    side: "away",
    enabled: active === "away",
  });
  const homePreview = useNbaTeamPreview({
    espnEventId: detail.espnEventId,
    side: "home",
    enabled: active === "home",
  });
  const teamPreviewQuery = active === "home" ? homePreview : awayPreview;

  return (
    <>
      <NbaPregameBroadcastHeader
        detail={detail}
        tabs={tabs}
        activeTab={active}
        onTabChange={select}
      />
      <div
        id={`nba-pregame-${active}-panel`}
        role="tabpanel"
        aria-labelledby={`nba-pregame-${active}-tab`}
        data-testid="nba-game-boards"
        className={
          active === "away" || active === "home" ? NBA_STACK : undefined
        }
      >
        {active === "away" || active === "home" ? (
          <NbaTeamPreview
            data={teamPreviewQuery.data ?? null}
            isPending={teamPreviewQuery.isPending}
            error={
              teamPreviewQuery.isError ? "Failed to load team preview" : null
            }
          />
        ) : (
          <div className={NBA_PREVIEW_GRID}>
            <div
              data-testid="nba-preview-left-column"
              className={NBA_PREVIEW_COLUMN}
            >
              <ProjectedStarters detail={detail} />
              <NbaHotStreaks detail={detail} />
              <NbaGameLeaders detail={detail} />
              <NbaSeasonTeamStats detail={detail} />
            </div>
            <div
              data-testid="nba-preview-right-column"
              className={NBA_PREVIEW_COLUMN}
            >
              <NbaKalshiPrediction detail={detail} />
              <NbaGameOddsBoard
                detail={detail}
                boards={boards}
                isPending={oddsQuery.isPending}
                lines={linesQuery.data?.books ?? null}
              />
              <InjuryReport detail={detail} />
              <NbaGameInfo detail={detail} />
            </div>
          </div>
        )}
      </div>
    </>
  );
}
