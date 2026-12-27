import { useState } from "react";
import { MlbBoxScore } from "./MlbBoxScore";
import {
  MlbLiveBroadcastHeader,
  type LiveTab,
} from "./MlbLiveBroadcastHeader";
import { MlbFinalLinescoreCard } from "./MlbFinalLinescoreCard";
import { MlbFinalPlayFeed } from "./MlbFinalPlayFeed";
import { MlbFinalTeamStats } from "./MlbFinalTeamStats";
import { MlbHitChart } from "./MlbHitChart";
import { MlbGameInfo } from "./MlbGameInfo";
import { MlbLiveMatchupPanel } from "./MlbLiveMatchupPanel";
import { MlbPitchZone } from "./MlbPitchZone";
import { MlbLineTracker } from "./MlbLineTracker";
import { MlbWinProbability } from "./MlbWinProbability";
import type { MlbGameDetailView } from "../lib/types";
import {
  MLB_GAME_WRAP,
  MLB_PREVIEW_COLUMN,
  MLB_PREVIEW_GRID,
} from "./mlbGameLayout";

export function MlbLiveCenter({ detail }: { detail: MlbGameDetailView }) {
  const [activeTab, setActiveTab] = useState<LiveTab>("summary");

  return (
    <div data-testid="mlb-live-center" className={MLB_GAME_WRAP}>
      <MlbLiveBroadcastHeader
        detail={detail}
        activeTab={activeTab}
        onTabChange={setActiveTab}
      />
      {activeTab === "summary" ? (
        <div
          id="mlb-live-summary-panel"
          role="tabpanel"
          aria-labelledby="mlb-live-summary-tab"
          className={`${MLB_PREVIEW_GRID} text-[18px]`}
        >
          <div data-testid="mlb-summary-main" className={MLB_PREVIEW_COLUMN}>
            <MlbLiveMatchupPanel detail={detail} />
            {detail.situation ? (
              <MlbPitchZone situation={detail.situation} />
            ) : null}
            <MlbFinalPlayFeed detail={detail} />
          </div>
          <div data-testid="mlb-summary-side" className={MLB_PREVIEW_COLUMN}>
            <MlbFinalLinescoreCard detail={detail} />
            <MlbFinalTeamStats detail={detail} />
            <MlbWinProbability detail={detail} compact />
            <MlbLineTracker detail={detail} />
            <MlbHitChart detail={detail} />
            <MlbGameInfo detail={detail} />
          </div>
        </div>
      ) : (
        <div
          id="mlb-live-boxscore-panel"
          role="tabpanel"
          aria-labelledby="mlb-live-boxscore-tab"
        >
          <MlbBoxScore detail={detail} sideBySide />
        </div>
      )}
    </div>
  );
}
