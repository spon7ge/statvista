import { useState } from "react";
import { IconShare } from "@/shared/ui/Icons";
import { nbaTeamName } from "../league/nbaTeamNames";
import type { GameDetail, GameDetailTeam } from "../lib/types";
import { relativeLuminance } from "./WnbaPlayFeed";

function slabInk(color: string): string {
  return relativeLuminance(color) > 0.45 ? "text-c1" : "text-c3";
}

function TeamLogo({ url }: { url: string }) {
  const [failed, setFailed] = useState(false);
  if (failed) return null;
  return (
    <img
      src={url}
      alt=""
      role="presentation"
      className="size-28 shrink-0 object-contain opacity-90 sm:size-32"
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
      className={`relative flex min-h-[8.5rem] flex-col justify-center px-5 py-5 ${
        isAway ? "items-end text-right" : "items-start text-left"
      }`}
      style={{ backgroundColor: team.color }}
    >
      {team.logoUrl ? (
        <div
          className={`pointer-events-none absolute inset-y-0 z-10 flex items-center ${
            isAway ? "left-0 pl-3" : "right-0 pr-3"
          }`}
          data-testid={`nba-pregame-logo-${side}`}
        >
          <TeamLogo url={team.logoUrl} />
        </div>
      ) : null}
      <div
        data-testid={`nba-pregame-meta-${side}`}
        className={`relative z-20 flex flex-col gap-1 ${
          isAway ? "items-end" : "items-start"
        }`}
      >
        {team.record ? (
          <span className={`text-sm font-medium ${ink}`}>{team.record}</span>
        ) : null}
        <span className={`text-lg font-bold ${ink}`}>
          {nbaTeamName(team.abbrev, team.name)}
        </span>
        {team.last10 ? (
          <span className={`text-xs font-medium ${ink}`}>
            {team.last10} in Last 10
          </span>
        ) : null}
      </div>
    </div>
  );
}

export function NbaPregameBroadcastHeader({ detail }: { detail: GameDetail }) {
  return (
    <div data-testid="nba-pregame-broadcast-header" className="space-y-3">
      <div className="flex items-center justify-between px-1 text-[14px]">
        <span className="font-medium text-c3">{detail.statusLabel}</span>
        <button
          type="button"
          aria-label="Share"
          className="rounded p-1 text-c3 hover:text-c3"
        >
          <IconShare className="size-4" aria-hidden />
        </button>
      </div>
      <div className="grid grid-cols-2 overflow-hidden rounded">
        <TeamSlab team={detail.away} side="away" />
        <TeamSlab team={detail.home} side="home" />
      </div>
    </div>
  );
}
