import type { GameDetail } from "../lib/types";
import { BoxScore } from "./BoxScore";
import { NbaBroadcastHeader } from "./NbaBroadcastHeader";
import { NbaGameInfo } from "./NbaGameInfo";
import { NbaPlayFeed } from "./NbaPlayFeed";
import { NbaQuarterScoreCard } from "./NbaQuarterScoreCard";
import { NbaTeamStatsCard } from "./NbaTeamStatsCard";
import { ShotChart } from "./ShotChart";
import { TopPerformers } from "./GameTopPerformers";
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
  const showcaseFinal = detail.status === "final";
  const showTopPerformers =
    detail.status === "live" || detail.status === "halftime";
  return (
    <div data-testid={testId} className="space-y-4">
      <NbaBroadcastHeader detail={detail} />
      <GameTabs tabs={tabs} active={active} onSelect={select} idPrefix="nba-">
        {(tab) =>
          tab === "summary" ? (
            <div className="grid items-start gap-4 text-[16px] lg:grid-cols-2">
              {showcaseFinal ? (
                <div className="space-y-4 lg:col-span-2">
                  <TopPerformers detail={detail} />
                  <WinProbabilityPanel detail={detail} />
                </div>
              ) : null}
              <div className="space-y-4">
                {showTopPerformers ? <TopPerformers detail={detail} /> : null}
                <ShotChart detail={detail} />
                <NbaPlayFeed detail={detail} />
              </div>
              <div className="space-y-4">
                <NbaQuarterScoreCard detail={detail} />
                <NbaTeamStatsCard detail={detail} />
                {showcaseFinal ? null : <WinProbabilityPanel detail={detail} />}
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
            <BoxScore detail={detail} />
          )
        }
      </GameTabs>
    </div>
  );
}
