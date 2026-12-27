import type { GameDetail } from "../lib/types";
import { BoxScore } from "./BoxScore";
import { NbaBroadcastHeader } from "./NbaBroadcastHeader";
import { NbaGameInfo } from "./NbaGameInfo";
import { NbaPlayFeed } from "./NbaPlayFeed";
import { NbaQuarterScoreCard } from "./NbaQuarterScoreCard";
import { NbaTeamStatsCard } from "./NbaTeamStatsCard";
import { ShotChart } from "./ShotChart";
import { TopPerformers } from "./GameTopPerformers";
import {
  NBA_HEADER_TABS,
  NBA_PREVIEW_COLUMN,
  NBA_PREVIEW_GRID,
} from "./nbaGameLayout";
import { useGameTab } from "./stats/GameTabs";
import { NbaLineTracker } from "./NbaLineTracker";
import { NbaKalshiPrediction } from "./NbaKalshiPrediction";

export function NbaInGameCenter({
  detail,
}: {
  detail: GameDetail;
  testId?: "nba-live-center" | "nba-final-center";
}) {
  const { tabs, active, select } = useGameTab(detail.status, {
    away: detail.away.name,
    home: detail.home.name,
  });
  return (
    <>
      <NbaBroadcastHeader detail={detail} />
      <div data-testid="nba-game-header-tabs" className={NBA_HEADER_TABS}>
        <div
          role="tablist"
          aria-label="Game details"
          className="flex items-center justify-center gap-1"
        >
          {tabs.map((tab) => (
            <button
              key={tab.id}
              id={`nba-${tab.id}-tab`}
              type="button"
              role="tab"
              aria-selected={active === tab.id}
              aria-controls={`nba-${tab.id}-panel`}
              className={`border-b-2 px-5 py-3 text-[16px] font-medium transition-colors ${
                active === tab.id
                  ? "border-c4 text-c3"
                  : "border-transparent text-c3 hover:text-c3"
              }`}
              onClick={() => select(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>
      <div
        id={`nba-${active}-panel`}
        role="tabpanel"
        aria-labelledby={`nba-${active}-tab`}
        data-testid="nba-game-boards"
      >
        {active === "summary" ? (
          <div className={NBA_PREVIEW_GRID}>
            <div data-testid="nba-summary-main" className={NBA_PREVIEW_COLUMN}>
              <ShotChart detail={detail} />
              <NbaPlayFeed detail={detail} />
            </div>
            <div data-testid="nba-summary-side" className={NBA_PREVIEW_COLUMN}>
              <NbaQuarterScoreCard detail={detail} />
              <NbaKalshiPrediction detail={detail} />
              <NbaLineTracker detail={detail} />
              <TopPerformers detail={detail} />
              <NbaTeamStatsCard detail={detail} />
              <NbaGameInfo detail={detail} />
            </div>
          </div>
        ) : (
          <BoxScore detail={detail} />
        )}
      </div>
    </>
  );
}
