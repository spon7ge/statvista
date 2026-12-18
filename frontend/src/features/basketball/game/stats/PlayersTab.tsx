import { useState } from "react";
import { useGamePlayers } from "@/features/basketball/hooks/useGamePlayers";
import { resolveNbaTeamColor } from "@/features/basketball/league/nbaTeamColors";
import { GameSection } from "@/shared/ui/GameSection";
import type { GameTeamLeader } from "./gamePlayers";
import { PlayerStatTable } from "./PlayerStatTable";

function LeaderHeadshot({ leader }: { leader: GameTeamLeader }) {
  const [imgFailed, setImgFailed] = useState(false);
  const showImg = Boolean(leader.headshot_url) && !imgFailed;
  const initial = (leader.last_name.trim()[0] ?? "?").toUpperCase();

  if (showImg) {
    return (
      <img
        src={leader.headshot_url!}
        alt=""
        data-testid={`nba-players-leader-headshot-${leader.key}`}
        className="mt-2 size-14 rounded-full bg-c2 object-cover"
        onError={() => setImgFailed(true)}
      />
    );
  }

  return (
    <span
      data-testid={`nba-players-leader-headshot-fallback-${leader.key}`}
      className="mt-2 flex size-14 items-center justify-center rounded-full bg-c2 text-lg font-semibold text-c3"
    >
      {initial}
    </span>
  );
}

function TeamLeaderCards({
  leaders,
  accentColor,
}: {
  leaders: GameTeamLeader[];
  accentColor: string;
}) {
  if (leaders.length === 0) return null;

  return (
    <GameSection className="w-full !p-3">
      <h2 className="text-center font-semibold text-c3">Team Leaders</h2>
      <div className="mt-3 grid grid-cols-5 gap-2">
        {leaders.map((leader) => (
          <div
            key={leader.key}
            data-testid={`nba-players-leader-card-${leader.key}`}
            className="flex flex-col items-center rounded p-2 text-center"
            style={{ backgroundColor: accentColor }}
          >
            <span className="text-[14px] font-semibold tracking-wide text-c3">
              {leader.label}
            </span>
            <span className="mt-1 text-[20px] font-semibold tabular-nums text-c3">
              {leader.value}
            </span>
            {leader.rank != null ? (
              <span className="text-[14px] text-c3">{`#${leader.rank}`}</span>
            ) : null}
            <span className="mt-2 text-[14px] font-semibold uppercase text-c3">
              {leader.last_name}
            </span>
            <LeaderHeadshot leader={leader} />
          </div>
        ))}
      </div>
    </GameSection>
  );
}

export function PlayersTab({ espnEventId }: { espnEventId: string }) {
  const query = useGamePlayers(espnEventId);
  const [side, setSide] = useState<"away" | "home">("away");
  const data = query.data;
  const team = data ? (side === "away" ? data.away : data.home) : null;

  if (query.isPending) {
    return <p className="text-[14px] text-c3">Loading players…</p>;
  }
  if (query.isError || !data || !team) {
    return <p className="text-[14px] text-c3">Players are unavailable.</p>;
  }

  return (
    <div data-testid="nba-players-tab" className="space-y-3">
      <div className="flex justify-center">
        <div
          role="group"
          aria-label="Players team"
          className="flex rounded-full bg-c2 p-1"
        >
          {(["away", "home"] as const).map((id) => (
            <button
              key={id}
              type="button"
              aria-pressed={side === id}
              className={`rounded-full px-4 py-1.5 text-[14px] font-semibold transition-colors ${
                side === id
                  ? "bg-[var(--white)] text-c1"
                  : "text-c3 hover:text-c4"
              }`}
              onClick={() => setSide(id)}
            >
              {data[id].team.abbrev}
            </button>
          ))}
        </div>
      </div>
      <TeamLeaderCards
        leaders={team.leaders}
        accentColor={resolveNbaTeamColor(team.team.abbrev, "rgba(255,255,255,0.5)")}
      />
      <PlayerStatTable players={team.players} />
    </div>
  );
}
