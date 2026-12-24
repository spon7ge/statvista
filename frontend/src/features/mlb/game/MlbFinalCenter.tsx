import { useState } from "react";
import { MlbBoxScore } from "./MlbBoxScore";
import {
  MlbFinalBroadcastHeader,
  type FinalTab,
} from "./MlbFinalBroadcastHeader";
import { MlbFinalLinescoreCard } from "./MlbFinalLinescoreCard";
import { MlbFinalPlayFeed } from "./MlbFinalPlayFeed";
import { MlbFinalTeamStats } from "./MlbFinalTeamStats";
import { MlbHitChart } from "./MlbHitChart";
import { MlbGameInfo } from "./MlbGameInfo";
import { MlbPlayerOfTheGame } from "./MlbPlayerOfTheGame";
import { MlbLineTracker } from "./MlbLineTracker";
import { MlbWinProbability } from "./MlbWinProbability";
import type { MlbGameDetailView } from "../lib/types";
import { MLB_BOARDS, MLB_GAME_WRAP } from "./mlbGameLayout";

export function MlbFinalCenter({ detail }: { detail: MlbGameDetailView }) {
  const [activeTab, setActiveTab] = useState<FinalTab>("summary");

  return (
    <div data-testid="mlb-final-center" className={MLB_GAME_WRAP}>
      <MlbFinalBroadcastHeader
        detail={detail}
        activeTab={activeTab}
        onTabChange={setActiveTab}
      />
      {activeTab === "summary" ? (
        <div
          id="mlb-final-summary-panel"
          role="tabpanel"
          aria-labelledby="mlb-final-summary-tab"
          className={`${MLB_BOARDS} text-[18px]`}
        >
          <MlbPlayerOfTheGame detail={detail} />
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
          id="mlb-final-boxscore-panel"
          role="tabpanel"
          aria-labelledby="mlb-final-boxscore-tab"
        >
          <MlbBoxScore detail={detail} sideBySide />
        </div>
      )}
    </div>
  );
}
