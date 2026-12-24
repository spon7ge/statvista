import { GameTabs, useGameTab } from "@/features/basketball/game/stats/GameTabs";
import { WinProbabilityPanel } from "@/features/basketball/game/WinProbabilityPanel";
import { NflBoxScore } from "./NflBoxScore";
import { NflBroadcastHeader } from "./NflBroadcastHeader";
import { NflField } from "./NflField";
import { NflGameInfo } from "./NflGameInfo";
import { NflLineTracker } from "./NflLineTracker";
import { NflPlayFeed } from "./NflPlayFeed";
import { NflQuarterScoreCard } from "./NflQuarterScoreCard";
import { NflTeamStatsCard } from "./NflTeamStatsCard";
import { NflTopPerformers } from "./NflTopPerformers";
import type { NflGameDetail } from "./types";

export function NflLiveCenter({
  detail,
  testId = "nfl-live-center",
  showField = true,
}: {
  detail: NflGameDetail;
  testId?: string;
  showField?: boolean;
}) {
  const { active, select } = useGameTab(detail.status, {
    away: detail.away.name,
    home: detail.home.name,
  });
  const tabs = [
    { id: "summary", label: "Summary" },
    { id: "boxscore", label: "Boxscore" },
  ];
  const selected = tabs.some((tab) => tab.id === active) ? active : "summary";
  return (
    <div data-testid={testId} className="space-y-4">
      <NflBroadcastHeader detail={detail} />
      <GameTabs tabs={tabs} active={selected} onSelect={select} idPrefix="nfl-">
        {(tab) =>
          tab === "summary" ? (
            <div className="grid items-start gap-4 text-[18px] lg:grid-cols-2">
              <div data-testid="nfl-summary-main" className="space-y-4">
                {showField ? <NflField detail={detail} /> : null}
                <NflPlayFeed detail={detail} />
              </div>
              <div data-testid="nfl-summary-side" className="space-y-4">
                <NflQuarterScoreCard detail={detail} />
                {detail.winProbability?.timeline.length ? (
                  <WinProbabilityPanel detail={detail} />
                ) : null}
                <NflLineTracker detail={detail} />
                <NflTopPerformers detail={detail} />
                <NflTeamStatsCard detail={detail} />
                <NflGameInfo detail={detail} />
              </div>
            </div>
          ) : (
            <NflBoxScore detail={detail} />
          )
        }
      </GameTabs>
    </div>
  );
}
