import type { GameDetail } from "../lib/types";
import { BoxScore } from "./BoxScore";
import { WnbaBroadcastHeader } from "./WnbaBroadcastHeader";
import { WnbaGameInfo } from "./WnbaGameInfo";
import { WnbaPlayFeed } from "./WnbaPlayFeed";
import { WnbaQuarterScoreCard } from "./WnbaQuarterScoreCard";
import { WnbaTeamStatsCard } from "./WnbaTeamStatsCard";
import { ShotChart } from "./ShotChart";
import { TopPerformers } from "./GameTopPerformers";
import {
  NBA_HEADER_TABS,
  NBA_PREVIEW_COLUMN,
  NBA_PREVIEW_GRID,
} from "./nbaGameLayout";
import { useGameTab } from "./stats/GameTabs";
import { WnbaKalshiPrediction } from "./WnbaKalshiPrediction";

export function WnbaInGameCenter({
  detail,
}: {
  detail: GameDetail;
  testId?: "wnba-live-center" | "wnba-final-center";
}) {
  const { tabs, active, select } = useGameTab(detail.status, {
    away: detail.away.name,
    home: detail.home.name,
  });
  return (
    <>
      <WnbaBroadcastHeader detail={detail} />
      <div data-testid="wnba-game-header-tabs" className={NBA_HEADER_TABS}>
        <div
          role="tablist"
          aria-label="Game details"
          className="flex items-center justify-center gap-1"
        >
          {tabs.map((tab) => (
            <button
              key={tab.id}
              id={`wnba-${tab.id}-tab`}
              type="button"
              role="tab"
              aria-selected={active === tab.id}
              aria-controls={`wnba-${tab.id}-panel`}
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
        id={`wnba-${active}-panel`}
        role="tabpanel"
        aria-labelledby={`wnba-${active}-tab`}
        data-testid="wnba-game-boards"
      >
        {active === "summary" ? (
          <div className={NBA_PREVIEW_GRID}>
            <div data-testid="wnba-summary-main" className={NBA_PREVIEW_COLUMN}>
              <ShotChart detail={detail} />
              <WnbaPlayFeed detail={detail} />
            </div>
            <div data-testid="wnba-summary-side" className={NBA_PREVIEW_COLUMN}>
              <WnbaQuarterScoreCard detail={detail} />
              <WnbaKalshiPrediction detail={detail} />
              <TopPerformers detail={detail} />
              <WnbaTeamStatsCard detail={detail} />
              <WnbaGameInfo detail={detail} />
            </div>
          </div>
        ) : (
          <BoxScore detail={detail} />
        )}
      </div>
    </>
  );
}
