import { useWnbaOdds } from "@/features/basketball/hooks/useWnbaOdds";
import { useWnbaTeamPreview } from "@/features/basketball/hooks/useWnbaTeamPreview";
import { collectWnbaOddsBookBoards } from "../lib/wnbaOddsBoard";
import type { GameDetail } from "../lib/types";
import { InjuryReport } from "./InjuryReport";
import { WnbaKalshiPrediction } from "./WnbaKalshiPrediction";
import { WnbaGameInfo } from "./WnbaGameInfo";
import { WnbaGameLeaders } from "./WnbaGameLeaders";
import { NbaHotStreaks } from "./NbaHotStreaks";
import { WnbaGameOddsBoard } from "./WnbaGameOddsBoard";
import { WnbaPregameBroadcastHeader } from "./WnbaPregameBroadcastHeader";
import { WnbaSeasonTeamStats } from "./WnbaSeasonTeamStats";
import { WnbaTeamPreview } from "./WnbaTeamPreview";
import { ProjectedStarters } from "./ProjectedStarters";
import {
  NBA_PREVIEW_COLUMN,
  NBA_PREVIEW_GRID,
  NBA_STACK,
} from "./nbaGameLayout";
import { wnbaTeamName } from "../league/wnbaTeamNames";
import { useGameTab } from "./stats/GameTabs";

export function WnbaPregameCenter({ detail }: { detail: GameDetail }) {
  const { tabs, active, select } = useGameTab(detail.status, {
    away: wnbaTeamName(detail.away.abbrev, detail.away.name),
    home: wnbaTeamName(detail.home.abbrev, detail.home.name),
  });
  const oddsQuery = useWnbaOdds();
  const boards = collectWnbaOddsBookBoards(
    oddsQuery.data,
    detail.away.abbrev,
    detail.home.abbrev,
  );
  const awayPreview = useWnbaTeamPreview({
    espnEventId: detail.espnEventId,
    side: "away",
    enabled: active === "away",
  });
  const homePreview = useWnbaTeamPreview({
    espnEventId: detail.espnEventId,
    side: "home",
    enabled: active === "home",
  });
  const teamPreviewQuery = active === "home" ? homePreview : awayPreview;

  return (
    <>
      <WnbaPregameBroadcastHeader
        detail={detail}
        tabs={tabs}
        activeTab={active}
        onTabChange={select}
      />
      <div
        id={`wnba-pregame-${active}-panel`}
        role="tabpanel"
        aria-labelledby={`wnba-pregame-${active}-tab`}
        data-testid="wnba-game-boards"
        className={
          active === "away" || active === "home" ? NBA_STACK : undefined
        }
      >
        {active === "away" || active === "home" ? (
          <WnbaTeamPreview
            data={teamPreviewQuery.data ?? null}
            isPending={teamPreviewQuery.isPending}
            error={
              teamPreviewQuery.isError ? "Failed to load team preview" : null
            }
          />
        ) : (
          <div className={NBA_PREVIEW_GRID}>
            <div
              data-testid="wnba-preview-left-column"
              className={NBA_PREVIEW_COLUMN}
            >
              <ProjectedStarters detail={detail} />
              <NbaHotStreaks detail={detail} />
              <WnbaGameLeaders detail={detail} />
              <WnbaSeasonTeamStats detail={detail} />
            </div>
            <div
              data-testid="wnba-preview-right-column"
              className={NBA_PREVIEW_COLUMN}
            >
              <WnbaKalshiPrediction detail={detail} />
              <WnbaGameOddsBoard
                detail={detail}
                boards={boards}
                isPending={oddsQuery.isPending}
              />
              <InjuryReport detail={detail} />
              <WnbaGameInfo detail={detail} />
            </div>
          </div>
        )}
      </div>
    </>
  );
}
