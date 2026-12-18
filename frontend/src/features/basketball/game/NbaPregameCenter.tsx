import { useNbaOdds } from "@/features/basketball/hooks/useNbaOdds";
import { collectNbaOddsBookBoards } from "../lib/nbaOddsBoard";
import type { GameDetail } from "../lib/types";
import { InjuryReport } from "./InjuryReport";
import { MatchupPrediction } from "./MatchupPrediction";
import { NbaGameInfo } from "./NbaGameInfo";
import { NbaGameLeaders } from "./NbaGameLeaders";
import { NbaGameOddsBoard } from "./NbaGameOddsBoard";
import { NbaPregameBroadcastHeader } from "./NbaPregameBroadcastHeader";
import { NbaSeasonTeamStats } from "./NbaSeasonTeamStats";
import { ProjectedStarters } from "./ProjectedStarters";
import { GameTabs, useGameTab } from "./stats/GameTabs";
import { PlayersTab } from "./stats/PlayersTab";
import { PropsTab } from "./stats/PropsTab";

export function NbaPregameCenter({ detail }: { detail: GameDetail }) {
  const { tabs, active, select } = useGameTab(detail.status, {
    away: detail.away.name,
    home: detail.home.name,
  });
  const oddsQuery = useNbaOdds();
  const boards = collectNbaOddsBookBoards(
    oddsQuery.data,
    detail.away.abbrev,
    detail.home.abbrev,
  );

  return (
    <div data-testid="nba-pregame-center" className="space-y-4">
      <NbaPregameBroadcastHeader detail={detail} />
      <GameTabs
        tabs={tabs}
        active={active}
        onSelect={select}
        idPrefix="nba-pregame-"
      >
        {(tab) =>
          tab === "preview" ? (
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
                <MatchupPrediction detail={detail} />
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
                <InjuryReport detail={detail} />
              </div>
            </div>
          ) : tab === "props" ? (
            <PropsTab
              espnEventId={detail.espnEventId}
              status={detail.status}
              injuries={[
                ...(detail.injuries?.away ?? []),
                ...(detail.injuries?.home ?? []),
              ]}
            />
          ) : (
            <PlayersTab espnEventId={detail.espnEventId} />
          )
        }
      </GameTabs>
    </div>
  );
}
