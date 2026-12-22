import { useState } from "react";
import { formatPregameTipLabel } from "@/shared/lib/pregameTipLabel";
import { nbaTeamName } from "../league/nbaTeamNames";
import type { GameDetail, GameDetailTeam } from "../lib/types";
import type { GameTab } from "./stats/GameTabs";
import { slabInk } from "./WnbaPlayFeed";

function TeamLogo({ url }: { url: string }) {
  const [failed, setFailed] = useState(false);
  if (failed) return null;
  return (
    <img
      src={url}
      alt=""
      role="presentation"
      className="h-[5.5rem] w-[5.5rem] shrink-0 object-contain opacity-90 sm:h-[9.25rem] sm:w-[9.25rem]"
      onError={() => setFailed(true)}
    />
  );
}

function TeamSlab({
  team,
  side,
}: {
  team: GameDetailTeam;
  side: "away" | "home";
}) {
  const isAway = side === "away";
  const ink = slabInk(team.color);
  return (
    <div
      data-testid={`nba-pregame-slab-${side}`}
      className={`relative flex min-h-[8.5rem] flex-col justify-center gap-2 px-3 py-3 sm:min-h-[10.5rem] sm:flex-row sm:items-center sm:gap-0 sm:px-3 sm:py-2 ${
        isAway ? "items-end sm:justify-end" : "items-start sm:justify-start"
      }`}
      style={{ backgroundColor: team.color }}
    >
      {team.logoUrl ? (
        <div
          className={`z-10 flex items-center sm:pointer-events-none sm:absolute sm:inset-y-0 ${
            isAway ? "sm:left-0 sm:pl-2" : "order-first sm:order-none sm:right-0 sm:pr-2"
          }`}
          data-testid={`nba-pregame-logo-${side}`}
        >
          <TeamLogo url={team.logoUrl} />
        </div>
      ) : null}
      <div
        data-testid={`nba-pregame-meta-${side}`}
        className={`relative z-20 flex flex-col gap-1 ${
          isAway
            ? "items-end text-right sm:items-end sm:pr-3"
            : "items-start text-left sm:items-start sm:pl-3"
        }`}
      >
        <span className={`text-lg font-bold ${ink}`}>
          {nbaTeamName(team.abbrev, team.name)}
        </span>
        {team.record ? (
          <span className={`text-sm font-medium ${ink}`}>{team.record}</span>
        ) : null}
        {team.last10 ? (
          <span className={`text-xs font-medium ${ink}`}>
            {team.last10} in Last 10
          </span>
        ) : null}
      </div>
    </div>
  );
}

export function NbaPregameBroadcastHeader({
  detail,
  tabs,
  activeTab,
  onTabChange,
}: {
  detail: GameDetail;
  tabs: GameTab[];
  activeTab: string;
  onTabChange: (id: string) => void;
}) {
  const broadcast = detail.broadcast?.trim() || null;

  return (
    <div
      data-testid="nba-pregame-broadcast-header"
      className="overflow-hidden rounded-[16px] bg-c2"
    >
      <div
        data-testid="nba-pregame-broadcast-meta"
        className="flex items-center justify-between gap-3 bg-c2 px-4 py-3 text-[14px] font-medium text-c3"
      >
        <span>{broadcast}</span>
        <span className="ml-auto">
          {formatPregameTipLabel({
            statusLabel: detail.statusLabel,
            gameDate: detail.gameDate,
          })}
        </span>
      </div>
      <div className="grid grid-cols-2">
        <TeamSlab team={detail.away} side="away" />
        <TeamSlab team={detail.home} side="home" />
      </div>
      <div
        role="tablist"
        aria-label="Game details"
        className="flex items-center justify-center gap-1 bg-c2"
      >
        {tabs.map((tab) => (
          <button
            key={tab.id}
            id={`nba-pregame-${tab.id}-tab`}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            aria-controls={`nba-pregame-${tab.id}-panel`}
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
  );
}
