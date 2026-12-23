import { useState } from "react";
import type { MlbGameDetailTeam, MlbGameDetailView } from "../lib/types";
import {
  MLB_HEADER_BANNER,
  MLB_HEADER_TABS,
  MLB_HEADER_TOP,
  mlbSlabInk,
} from "./mlbGameLayout";

export type FinalTab = "summary" | "boxscore";

function TeamLogo({ url }: { url: string }) {
  const [failed, setFailed] = useState(false);
  if (failed) return null;
  return (
    <img
      src={url}
      alt=""
      role="presentation"
      className="h-[90px] w-auto max-w-[140px] shrink-0 object-contain opacity-90"
      onError={() => setFailed(true)}
    />
  );
}

function resolveWinner(
  away: MlbGameDetailTeam,
  home: MlbGameDetailTeam,
): "away" | "home" | null {
  if (away.score == null || home.score == null) return null;
  if (away.score > home.score) return "away";
  if (home.score > away.score) return "home";
  return null;
}

function ScoreSlab({
  team,
  side,
  isWinner,
}: {
  team: MlbGameDetailTeam;
  side: "away" | "home";
  isWinner: boolean;
}) {
  const isAway = side === "away";
  const ink = mlbSlabInk(team.color);
  const record = team.record ? (
    <span className={`text-[13px] font-bold tracking-wide ${ink}`}>{team.record}</span>
  ) : null;
  const abbrev = (
    <span className={`text-[16px] font-bold tracking-wide ${ink}`}>{team.abbrev}</span>
  );

  return (
    <div
      data-testid={`mlb-final-score-slab-${side}`}
      data-winner={isWinner ? "true" : "false"}
      className={`relative flex h-[90px] min-w-0 flex-1 flex-col justify-center px-[13px] ${
        isAway ? "items-end text-right" : "items-start text-left"
      } ${isWinner ? "ring-2 ring-inset ring-c4" : ""}`}
      style={{ backgroundColor: team.color }}
    >
      {team.logoUrl ? (
        <div
          className={`pointer-events-none absolute inset-y-0 z-10 flex items-center ${
            isAway ? "left-0 pl-[13px]" : "right-0 pr-[13px]"
          }`}
          data-testid={`mlb-final-logo-${side}`}
        >
          <TeamLogo url={team.logoUrl} />
        </div>
      ) : null}
      <div
        className={`relative z-20 flex flex-col gap-0.5 ${
          isAway ? "items-end" : "items-start"
        }`}
      >
        <span className="inline-flex items-baseline gap-1.5">
          {isAway ? (
            <>
              {record}
              {record ? " " : null}
              {abbrev}
            </>
          ) : (
            <>
              {abbrev}
              {record ? " " : null}
              {record}
            </>
          )}
        </span>
        <span className={`text-[28px] font-bold tabular-nums leading-none ${ink}`}>
          {team.score ?? "–"}
        </span>
      </div>
    </div>
  );
}

export function MlbFinalBroadcastHeader({
  detail,
  activeTab,
  onTabChange,
}: {
  detail: MlbGameDetailView;
  activeTab: FinalTab;
  onTabChange: (tab: FinalTab) => void;
}) {
  const winner = resolveWinner(detail.away, detail.home);

  return (
    <>
      <div data-testid="mlb-game-header-meta" className={MLB_HEADER_TOP}>
        <span className="min-w-0 truncate text-[14px] font-medium text-c3">
          {detail.gameDateLabel ?? ""}
        </span>
        <span className="ml-auto shrink-0 text-[14px] font-medium text-c3">
          {detail.statusLabel}
        </span>
      </div>
      <div data-testid="mlb-game-header-banner" className={MLB_HEADER_BANNER}>
        <ScoreSlab
          team={detail.away}
          side="away"
          isWinner={winner === "away"}
        />
        <ScoreSlab
          team={detail.home}
          side="home"
          isWinner={winner === "home"}
        />
      </div>
      <div data-testid="mlb-game-header-tabs" className={MLB_HEADER_TABS}>
        <div
          role="tablist"
          aria-label="Game details"
          className="flex items-center justify-center gap-1"
        >
          {(["summary", "boxscore"] as const).map((tab) => (
            <button
              key={tab}
              id={`mlb-final-${tab}-tab`}
              type="button"
              role="tab"
              aria-selected={activeTab === tab}
              aria-controls={`mlb-final-${tab}-panel`}
              className={`border-b-2 px-5 py-3 text-[16px] font-medium capitalize transition-colors ${
                activeTab === tab
                  ? "border-c4 text-c3"
                  : "border-transparent text-c3 hover:text-c3"
              }`}
              onClick={() => onTabChange(tab)}
            >
              {tab === "summary" ? "Summary" : "Boxscore"}
            </button>
          ))}
        </div>
      </div>
    </>
  );
}
