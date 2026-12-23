import { useState } from "react";
import { formatPregameTipLabel } from "@/shared/lib/pregameTipLabel";
import type { MlbGameDetailTeam, MlbGameDetailView } from "../lib/types";
import {
  MLB_HEADER_BANNER,
  MLB_HEADER_TABS,
  MLB_HEADER_TOP,
  mlbSlabInk,
} from "./mlbGameLayout";

export type PregameTab = "preview" | "away" | "home";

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

function TeamSlab({
  team,
  side,
}: {
  team: MlbGameDetailTeam;
  side: "away" | "home";
}) {
  const isAway = side === "away";
  const ink = mlbSlabInk(team.color);
  return (
    <div
      data-testid={`mlb-pregame-slab-${side}`}
      className={`relative flex h-[90px] min-w-0 flex-1 items-center px-[13px] ${
        isAway ? "justify-end sm:justify-end" : "justify-start sm:justify-start"
      }`}
      style={{ backgroundColor: team.color }}
    >
      {team.logoUrl ? (
        <div
          className={`pointer-events-none absolute inset-y-0 z-10 flex items-center ${
            isAway ? "left-0 pl-[13px] sm:left-0" : "right-0 pr-[13px] sm:right-0"
          }`}
          data-testid={`mlb-pregame-logo-${side}`}
        >
          <TeamLogo url={team.logoUrl} />
        </div>
      ) : null}
      <div
        data-testid={`mlb-pregame-meta-${side}`}
        className={`relative z-20 flex min-w-0 flex-col gap-0.5 ${
          isAway
            ? "items-end text-right sm:items-end sm:pr-[13px]"
            : "items-start text-left sm:items-start sm:pl-[13px]"
        }`}
      >
        <span className={`truncate text-[16px] font-bold leading-tight ${ink}`}>
          {team.name}
        </span>
        {team.record ? (
          <span className={`text-[13px] font-medium leading-tight ${ink}`}>
            {team.record}
          </span>
        ) : null}
        {team.last10 ? (
          <span className={`text-[12px] font-medium leading-tight ${ink}`}>
            {team.last10} in Last 10
          </span>
        ) : null}
      </div>
    </div>
  );
}

export function MlbPregameBroadcastHeader({
  detail,
  activeTab,
  onTabChange,
}: {
  detail: MlbGameDetailView;
  activeTab: PregameTab;
  onTabChange: (tab: PregameTab) => void;
}) {
  const tabs: { id: PregameTab; label: string }[] = [
    { id: "preview", label: "Preview" },
    { id: "away", label: detail.away.name },
    { id: "home", label: detail.home.name },
  ];

  return (
    <>
      <div data-testid="mlb-game-header-meta" className={MLB_HEADER_TOP}>
        <span className="ml-auto shrink-0 text-[14px] font-medium text-c3">
          {formatPregameTipLabel({
            statusLabel: detail.statusLabel,
            gameDate: detail.gameDate,
            gameDateLabel: detail.gameDateLabel,
          })}
        </span>
      </div>
      <div data-testid="mlb-game-header-banner" className={MLB_HEADER_BANNER}>
        <TeamSlab team={detail.away} side="away" />
        <TeamSlab team={detail.home} side="home" />
      </div>
      <div data-testid="mlb-game-header-tabs" className={MLB_HEADER_TABS}>
        <div
          role="tablist"
          aria-label="Pregame details"
          className="flex items-center justify-center gap-1 bg-c2"
        >
          {tabs.map((tab) => (
            <button
              key={tab.id}
              id={`mlb-pregame-${tab.id}-tab`}
              type="button"
              role="tab"
              aria-selected={activeTab === tab.id}
              aria-controls={`mlb-pregame-${tab.id}-panel`}
              className={`border-b-2 px-5 py-3 text-[16px] font-medium transition-colors ${
                activeTab === tab.id
                  ? "border-c4 text-c3"
                  : "border-transparent text-muted hover:text-c3"
              }`}
              onClick={() => onTabChange(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>
    </>
  );
}
