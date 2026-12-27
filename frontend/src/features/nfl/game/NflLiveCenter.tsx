import { useGameTab } from "@/features/basketball/game/stats/GameTabs";
import { NflBoxScore } from "./NflBoxScore";
import { NflBroadcastHeader } from "./NflBroadcastHeader";
import { NflField } from "./NflField";
import { NflGameInfo } from "./NflGameInfo";
import { NflKalshiPrediction } from "./NflKalshiPrediction";
import { NflLineTracker } from "./NflLineTracker";
import { NflPlayFeed } from "./NflPlayFeed";
import { NflQuarterScoreCard } from "./NflQuarterScoreCard";
import { NflTeamStatsCard } from "./NflTeamStatsCard";
import { NflTopPerformers } from "./NflTopPerformers";
import {
  NFL_HEADER_TABS,
  NFL_PREVIEW_COLUMN,
  NFL_PREVIEW_GRID,
} from "./nflGameLayout";
import type { NflGameDetail } from "./types";

export function NflLiveCenter({
  detail,
  showField = true,
}: {
  detail: NflGameDetail;
  showField?: boolean;
}) {
  const { tabs, active, select } = useGameTab(detail.status, {
    away: detail.away.name,
    home: detail.home.name,
  });
  return (
    <>
      <NflBroadcastHeader detail={detail} />
      <div data-testid="nfl-game-header-tabs" className={NFL_HEADER_TABS}>
        <div
          role="tablist"
          aria-label="Game details"
          className="flex items-center justify-center gap-1"
        >
          {tabs.map((tab) => (
            <button
              key={tab.id}
              id={`nfl-${tab.id}-tab`}
              type="button"
              role="tab"
              aria-selected={active === tab.id}
              aria-controls={`nfl-${tab.id}-panel`}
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
        id={`nfl-${active}-panel`}
        role="tabpanel"
        aria-labelledby={`nfl-${active}-tab`}
        data-testid="nfl-game-boards"
      >
        {active === "summary" ? (
          <div className={NFL_PREVIEW_GRID}>
            <div data-testid="nfl-summary-main" className={NFL_PREVIEW_COLUMN}>
              {showField ? <NflField detail={detail} /> : null}
              <NflPlayFeed detail={detail} />
            </div>
            <div data-testid="nfl-summary-side" className={NFL_PREVIEW_COLUMN}>
              <NflQuarterScoreCard detail={detail} />
              <NflKalshiPrediction detail={detail} />
              <NflLineTracker detail={detail} />
              <NflTopPerformers detail={detail} />
              <NflTeamStatsCard detail={detail} />
              <NflGameInfo detail={detail} />
            </div>
          </div>
        ) : (
          <NflBoxScore detail={detail} />
        )}
      </div>
    </>
  );
}
