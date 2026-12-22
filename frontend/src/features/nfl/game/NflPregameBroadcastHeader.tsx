import { useState } from "react";
import { formatPregameTipLabel } from "@/shared/lib/pregameTipLabel";
import { slabInk } from "@/features/basketball/game/WnbaPlayFeed";
import type { GameTab } from "@/features/basketball/game/stats/GameTabs";
import { nflTeamName } from "../league/nflTeamNames";
import type { NflGameDetail, NflGameDetailTeam } from "./types";
import {
  NFL_HEADER_BANNER,
  NFL_HEADER_TABS,
  NFL_HEADER_TOP,
} from "./nflGameLayout";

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
  team: NflGameDetailTeam;
  side: "away" | "home";
}) {
  const isAway = side === "away";
  const ink = slabInk(team.color);
  return (
    <div
      data-testid={`nfl-pregame-slab-${side}`}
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
          data-testid={`nfl-pregame-logo-${side}`}
        >
          <TeamLogo url={team.logoUrl} />
        </div>
      ) : null}
      <div
        data-testid={`nfl-pregame-meta-${side}`}
        className={`relative z-20 flex min-w-0 flex-col gap-0.5 ${
          isAway
            ? "items-end text-right sm:items-end sm:pr-[13px]"
            : "items-start text-left sm:items-start sm:pl-[13px]"
        }`}
      >
        <span className={`truncate text-[16px] font-bold leading-tight ${ink}`}>
          {nflTeamName(team.abbrev, team.name)}
        </span>
        {team.record ? (
          <span className={`text-[13px] font-medium leading-tight ${ink}`}>
            {team.record}
          </span>
        ) : null}
        {team.last5 ? (
          <span className={`text-[12px] font-medium leading-tight ${ink}`}>
            {team.last5} in Last 5
          </span>
        ) : null}
      </div>
    </div>
  );
}

export function NflPregameBroadcastHeader({
  detail,
  tabs,
  activeTab,
  onTabChange,
}: {
  detail: NflGameDetail;
  tabs: GameTab[];
  activeTab: string;
  onTabChange: (id: string) => void;
}) {
  const broadcast = detail.broadcast?.trim() || null;

  return (
    <>
      <div data-testid="nfl-game-header-meta" className={NFL_HEADER_TOP}>
        <span className="min-w-0 truncate text-[14px] font-medium text-c3">
          {broadcast}
        </span>
        <span className="ml-auto shrink-0 text-[14px] font-medium text-c3">
          {formatPregameTipLabel({
            statusLabel: detail.statusLabel,
            gameDate: detail.gameDate,
          })}
        </span>
      </div>
      <div data-testid="nfl-game-header-banner" className={NFL_HEADER_BANNER}>
        <TeamSlab team={detail.away} side="away" />
        <TeamSlab team={detail.home} side="home" />
      </div>
      <div data-testid="nfl-game-header-tabs" className={NFL_HEADER_TABS}>
        <div
          role="tablist"
          aria-label="Game details"
          className="flex items-center justify-center gap-1 bg-c2"
        >
          {tabs.map((tab) => (
            <button
              key={tab.id}
              id={`nfl-pregame-${tab.id}-tab`}
              type="button"
              role="tab"
              aria-selected={activeTab === tab.id}
              aria-controls={`nfl-pregame-${tab.id}-panel`}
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
