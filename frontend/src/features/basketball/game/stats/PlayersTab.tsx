import { useState } from "react";
import { useGamePlayers } from "@/features/basketball/hooks/useGamePlayers";
import { PlayerStatTable } from "./PlayerStatTable";
import { StaleNotice } from "./StaleNotice";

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
      <div className="flex items-center justify-between gap-3">
        <div role="group" aria-label="Players team">
          {(["away", "home"] as const).map((id) => (
            <button
              key={id}
              type="button"
              aria-pressed={side === id}
              className={`px-3 py-1 text-sm ${side === id ? "text-c4" : "text-c3"}`}
              onClick={() => setSide(id)}
            >
              {data[id].team.abbrev}
            </button>
          ))}
        </div>
        <p className="text-[13px] text-c3">
          {team.team.form.record ?? "—"} · L10 {team.team.form.last_10 ?? "—"} · Opp PTS{" "}
          {team.team.allowed.pts ?? "—"}
          {team.team.allowed.pts_rank != null ? ` (${team.team.allowed.pts_rank})` : ""}
        </p>
      </div>
      <StaleNotice
        stale={data.stats_as_of.stale}
        missing={data.warnings.includes("season_logs_missing")}
        throughDate={data.stats_as_of.through_date}
      />
      {team.leaders.length > 0 ? (
        <ul className="flex flex-wrap gap-3 text-[14px] text-c3">
          {team.leaders.map((leader) => (
            <li key={leader.key}>
              {leader.label} {leader.last_name} {leader.value}
            </li>
          ))}
        </ul>
      ) : null}
      <PlayerStatTable players={team.players} />
    </div>
  );
}
