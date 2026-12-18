import type { GameDetail } from "../lib/types";
import { BoxScore } from "./BoxScore";
import { NbaBroadcastHeader } from "./NbaBroadcastHeader";
import { NbaGameInfo } from "./NbaGameInfo";
import { NbaPlayFeed } from "./NbaPlayFeed";
import { NbaQuarterScoreCard } from "./NbaQuarterScoreCard";
import { NbaTeamStatsCard } from "./NbaTeamStatsCard";
import { ShotChart } from "./ShotChart";
import { useClosingLines } from "../hooks/useClosingLines";
import { GameTabs, useGameTab } from "./stats/GameTabs";
import { PlayersTab } from "./stats/PlayersTab";
import { PropsTab } from "./stats/PropsTab";
import { WinProbabilityPanel } from "./WinProbabilityPanel";

export function NbaInGameCenter({
  detail,
  testId,
}: {
  detail: GameDetail;
  testId: "nba-live-center" | "nba-final-center";
}) {
  const { tabs, active, select } = useGameTab(detail.status, {
    away: detail.away.name,
    home: detail.home.name,
  });
  const closing = useClosingLines(detail.gameDate, detail.league === "nba");
  return (
    <div data-testid={testId} className="space-y-4">
      <NbaBroadcastHeader detail={detail} />
      <GameTabs tabs={tabs} active={active} onSelect={select} idPrefix="nba-">
        {(tab) =>
          tab === "summary" ? (
            <div className="grid items-start gap-4 text-[16px] lg:grid-cols-2">
              <div className="space-y-4">
                <ShotChart detail={detail} />
                <NbaPlayFeed detail={detail} />
              </div>
              <div className="space-y-4">
                <NbaQuarterScoreCard detail={detail} />
                <NbaTeamStatsCard detail={detail} />
                <WinProbabilityPanel detail={detail} />
                <NbaGameInfo detail={detail} />
              </div>
            </div>
          ) : tab === "players" ? (
            <PlayersTab espnEventId={detail.espnEventId} />
          ) : tab === "props" ? (
            <PropsTab
              espnEventId={detail.espnEventId}
              status={detail.status}
              gameDate={detail.gameDate}
              injuries={[
                ...(detail.injuries?.away ?? []),
                ...(detail.injuries?.home ?? []),
              ]}
              players={[...(detail.boxScore?.away ?? []), ...(detail.boxScore?.home ?? [])]}
              columns={detail.boxScore?.columns ?? []}
            />
          ) : (
            <BoxScore detail={detail} closes={closing.data} />
          )
        }
      </GameTabs>
    </div>
  );
}
