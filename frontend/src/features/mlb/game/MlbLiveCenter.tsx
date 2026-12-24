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
import { MLB_BOARDS, MLB_GAME_WRAP } from "./mlbGameLayout";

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
          className={`${MLB_BOARDS} text-[18px]`}
        >
          <MlbLiveMatchupPanel detail={detail} />
          {detail.situation ? (
            <MlbPitchZone situation={detail.situation} />
          ) : null}
          <MlbFinalPlayFeed detail={detail} />
          <MlbFinalLinescoreCard detail={detail} />
          <MlbFinalTeamStats detail={detail} />
          <MlbWinProbability detail={detail} compact />
          <MlbLineTracker detail={detail} />
          <MlbHitChart detail={detail} />
          <MlbGameInfo detail={detail} />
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
