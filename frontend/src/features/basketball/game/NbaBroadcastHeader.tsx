import { useState } from "react";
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
      className="size-12 shrink-0 object-contain opacity-90 sm:size-28 md:size-32"
      onError={() => setFailed(true)}
    />
  );
}

function winner(
  away: GameDetailTeam,
  home: GameDetailTeam,
): "away" | "home" | null {
  if (away.score == null || home.score == null || away.score === home.score) {
    return null;
  }
  return away.score > home.score ? "away" : "home";
}

function TeamMeta({
  team,
  side,
  ink,
}: {
  team: GameDetailTeam;
  side: "away" | "home";
  ink: string;
}) {
  const record = team.record ? (
    <span className={`text-sm font-bold tracking-wide ${ink}`}>{team.record}</span>
  ) : null;
  const abbrev = (
    <span className={`text-lg font-bold tracking-wide ${ink}`}>{team.abbrev}</span>
  );

  return (
    <span
      data-testid={`nba-score-meta-${side}`}
      className="inline-flex items-baseline gap-1.5"
    >
      {side === "away" ? (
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
  );
}

function ScoreSlab({
  team,
  side,
  isWinner,
}: {
  team: GameDetailTeam;
  side: "away" | "home";
  isWinner: boolean;
}) {
  const isAway = side === "away";
  const ink = slabInk(team.color);
  return (
    <div
      data-testid={`nba-score-slab-${side}`}
      data-winner={isWinner ? "true" : "false"}
      className={`relative flex min-h-[8.5rem] flex-col justify-center px-5 py-5 ${
        isAway ? "items-end text-right" : "items-start text-left"
      } ${isWinner ? "ring-2 ring-inset ring-c4" : ""}`}
      style={{ backgroundColor: team.color }}
    >
      {team.logoUrl ? (
        <div
          className={`pointer-events-none absolute inset-y-0 z-10 flex items-center ${
            isAway ? "left-0 pl-3" : "right-0 pr-3"
          }`}
          data-testid={`nba-logo-${side}`}
        >
          <TeamLogo url={team.logoUrl} />
        </div>
      ) : null}
      <div
        className={`relative z-20 flex flex-col gap-1.5 ${
          isAway ? "items-end" : "items-start"
        }`}
      >
        <TeamMeta team={team} side={side} ink={ink} />
        <span
          className={`font-bold tabular-nums ${ink} ${
            isWinner ? "text-5xl" : "text-4xl"
          }`}
        >
          {team.score ?? "–"}
        </span>
      </div>
    </div>
  );
}

export function NbaBroadcastHeader({ detail }: { detail: GameDetail }) {
  const winningSide = winner(detail.away, detail.home);
  const inProgress =
    detail.status === "live" || detail.status === "halftime";

  return (
    <div data-testid="nba-broadcast-header" className="space-y-3">
      <div className="flex items-center justify-center px-1 text-[14px]">
        <span
          className={`flex items-center gap-2 ${
            inProgress ? "font-medium text-c4" : "font-medium text-c3"
          }`}
        >
          {inProgress ? (
            <span
              className="size-1.5 shrink-0 animate-pulse rounded-full bg-c4"
              aria-hidden
            />
          ) : null}
          {detail.statusLabel}
        </span>
      </div>
      <div className="grid grid-cols-2 overflow-hidden rounded">
        <ScoreSlab
          team={detail.away}
          side="away"
          isWinner={winningSide === "away"}
        />
        <ScoreSlab
          team={detail.home}
          side="home"
          isWinner={winningSide === "home"}
        />
      </div>
    </div>
  );
}
