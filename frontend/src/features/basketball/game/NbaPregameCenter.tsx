import { useNbaOdds } from "@/features/basketball/hooks/useNbaOdds";
import { useNbaTeamPreview } from "@/features/basketball/hooks/useNbaTeamPreview";
import { collectNbaOddsBookBoards } from "../lib/nbaOddsBoard";
import type { GameDetail } from "../lib/types";
import { InjuryReport } from "./InjuryReport";
import { MatchupPrediction } from "./MatchupPrediction";
import { NbaGameInfo } from "./NbaGameInfo";
import { NbaGameLeaders } from "./NbaGameLeaders";
import { NbaGameOddsBoard } from "./NbaGameOddsBoard";
import { NbaPregameBroadcastHeader } from "./NbaPregameBroadcastHeader";
import { NbaSeasonTeamStats } from "./NbaSeasonTeamStats";
import { NbaTeamPreview } from "./NbaTeamPreview";
import { ProjectedStarters } from "./ProjectedStarters";
import { nbaTeamName } from "../league/nbaTeamNames";
import { GameTabs, useGameTab } from "./stats/GameTabs";

export function NbaPregameCenter({ detail }: { detail: GameDetail }) {
  const { tabs, active, select } = useGameTab(detail.status, {
    away: nbaTeamName(detail.away.abbrev, detail.away.name),
    home: nbaTeamName(detail.home.abbrev, detail.home.name),
  });
  const oddsQuery = useNbaOdds();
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
    <div data-testid="nba-pregame-center" className="space-y-4">
      <NbaPregameBroadcastHeader
        detail={detail}
        tabs={tabs}
        activeTab={active}
        onTabChange={select}
      />
      <GameTabs
        tabs={tabs}
        active={active}
        onSelect={select}
        idPrefix="nba-pregame-"
        showTabList={false}
      >
        {(tab) =>
          tab === "away" || tab === "home" ? (
            <NbaTeamPreview
              data={teamPreviewQuery.data ?? null}
              isPending={teamPreviewQuery.isPending}
              error={
                teamPreviewQuery.isError ? "Failed to load team preview" : null
              }
            />
          ) : (
            <div
              data-testid="nba-preview-lineups-odds-grid"
              className="grid items-start gap-4 lg:grid-cols-2"
            >
              <div
                data-testid="nba-preview-left-column"
                className="min-w-0 space-y-4"
              >
                <ProjectedStarters detail={detail} />
                <NbaGameLeaders detail={detail} />
                <NbaSeasonTeamStats detail={detail} />
                <NbaGameInfo detail={detail} />
              </div>
              <div
                data-testid="nba-preview-right-column"
                className="min-w-0 space-y-4"
              >
                <NbaGameOddsBoard
                  detail={detail}
                  boards={boards}
                  isPending={oddsQuery.isPending}
                />
                <MatchupPrediction detail={detail} />
                <InjuryReport detail={detail} />
              </div>
            </div>
          )
        }
      </GameTabs>
    </div>
  );
}
