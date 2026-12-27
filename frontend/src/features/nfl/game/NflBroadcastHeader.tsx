import { useState } from "react";
import { formatWnbaGameDate } from "@/features/basketball/game/WnbaGameInfo";
import { slabInk } from "@/features/basketball/game/WnbaPlayFeed";
import type { NflGameDetail, NflGameDetailTeam } from "./types";
import { NFL_HEADER_BANNER, NFL_HEADER_TOP } from "./nflGameLayout";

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

function winner(
  away: NflGameDetailTeam,
  home: NflGameDetailTeam,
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
  team: NflGameDetailTeam;
  side: "away" | "home";
  ink: string;
}) {
  const record = team.record ? (
    <span className={`text-[13px] font-bold tracking-wide ${ink}`}>{team.record}</span>
  ) : null;
  const abbrev = (
    <span className={`text-[16px] font-bold tracking-wide ${ink}`}>{team.abbrev}</span>
  );

  return (
    <span
      data-testid={`nfl-score-meta-${side}`}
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
  team: NflGameDetailTeam;
  side: "away" | "home";
  isWinner: boolean;
}) {
  const isAway = side === "away";
  const ink = slabInk(team.color);
  return (
    <div
      data-testid={`nfl-score-slab-${side}`}
      data-winner={isWinner ? "true" : "false"}
      className={`relative flex h-[90px] min-w-0 flex-1 flex-col justify-center px-[13px] ${
        isAway ? "items-end text-right" : "items-start text-left"
      } ${isWinner ? "ring-2 ring-inset ring-c4" : ""}`}
      style={{ backgroundColor: team.color }}
    >
      {team.logoUrl ? (
        <div
          className={`pointer-events-none absolute inset-y-0 z-10 flex h-[90px] items-center ${
            isAway ? "left-0 pl-[13px]" : "right-0 pr-[13px]"
          }`}
          data-testid={`nfl-logo-${side}`}
        >
          <TeamLogo url={team.logoUrl} />
        </div>
      ) : null}
      <div
        className={`relative z-20 flex flex-col gap-0.5 ${
          isAway ? "items-end" : "items-start"
        }`}
      >
        <TeamMeta team={team} side={side} ink={ink} />
        <span className={`text-[28px] font-bold tabular-nums leading-none ${ink}`}>
          {team.score ?? "–"}
        </span>
      </div>
    </div>
  );
}

export function NflBroadcastHeader({ detail }: { detail: NflGameDetail }) {
  const winningSide = winner(detail.away, detail.home);
  const inProgress = detail.status === "live" || detail.status === "halftime";
  const left =
    detail.broadcast?.trim() ||
    (detail.gameDate ? formatWnbaGameDate(detail.gameDate) : null);

  return (
    <>
      <div data-testid="nfl-game-header-meta" className={NFL_HEADER_TOP}>
        <span className="min-w-0 truncate text-[14px] font-medium text-c3">
          {left}
        </span>
        <span
          className={`ml-auto flex shrink-0 items-center gap-2 text-[14px] ${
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
      <div data-testid="nfl-game-header-banner" className={NFL_HEADER_BANNER}>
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
    </>
  );
}
