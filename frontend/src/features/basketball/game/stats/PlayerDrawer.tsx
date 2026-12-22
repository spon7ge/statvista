import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
import { FormBars } from "./FormBars";
import { splitOf, type SplitGame } from "./playerSplits";

type LogGame = SplitGame & { date: string; min: number | null };

type Logs = {
  name: string;
  team_abbrev: string | null;
  games: LogGame[];
};

export function PlayerDrawer() {
  const [params, setParams] = useSearchParams();
  const slug = params.get("player");
  const opponent = params.get("opp");
  const homeAway = params.get("side") === "away" ? "away" : "home";
  const query = useQuery({
    queryKey: ["nba", "player-logs", slug],
    enabled: Boolean(slug),
    queryFn: async (): Promise<Logs> => {
      const response = await fetch(`${API_BASE}/api/nba/players/${slug}/logs?limit=82`);
      if (!response.ok) throw new Error("unavailable");
      return response.json();
    },
  });
  const [lineText, setLineText] = useState(params.get("line") ?? "");
  if (!slug) return null;
  const line = lineText.trim() === "" ? null : Number(lineText);
  const games = query.data?.games ?? [];
  const season = splitOf(games, Number.isFinite(line) ? line : null, "over");
  const l10 = splitOf(games.slice(0, 10), Number.isFinite(line) ? line : null, "over");
  const onSide = splitOf(
    games.filter((game) => game.home_away === homeAway),
    Number.isFinite(line) ? line : null,
    "over",
  );
  const versus = splitOf(
    games.filter((game) => game.opp === opponent),
    Number.isFinite(line) ? line : null,
    "over",
  );

  function close() {
    const next = new URLSearchParams(params);
    next.delete("player");
    setParams(next);
  }

  return (
    <aside
      data-testid="player-drawer"
      className="fixed inset-x-0 bottom-0 z-20 max-h-[70vh] overflow-auto bg-c2 p-4 md:inset-y-0 md:right-0 md:left-auto md:h-auto md:w-[480px] md:max-h-none"
      aria-label="Player log"
    >
      <div className="flex items-center justify-between">
        <h2 className="text-[18px] font-medium text-c3">
          {query.data?.name ?? slug}
          {query.data?.team_abbrev ? ` · ${query.data.team_abbrev}` : ""}
        </h2>
        <button type="button" className="text-sm text-c3" onClick={close}>
          Close
        </button>
      </div>
      <label className="mt-3 block text-[14px] text-c3">
        Line
        <input
          value={lineText}
          onChange={(event) => setLineText(event.target.value)}
          inputMode="decimal"
          className="ml-2 w-20 bg-c1 px-2 py-1"
        />
      </label>
      {query.isError ? <p className="mt-3 text-[14px] text-c3">No log for this player.</p> : null}
      <dl className="mt-3 grid grid-cols-2 gap-2 text-[14px] text-c3">
        <SplitLine label="Season" split={season} />
        <SplitLine label="L10" split={l10} />
        <SplitLine label="Tonight's side" split={onSide} />
        <SplitLine label={opponent ? `vs ${opponent}` : "vs opponent"} split={versus} />
      </dl>
      <div className="mt-3">
        <FormBars
          games={games.slice(0, 20).map((game) => ({ value: game.pts, low_min: false }))}
          line={Number.isFinite(line) ? (line as number) : 0}
        />
      </div>
      <table className="mt-3 w-full text-left text-[14px] text-c3">
        <tbody>
          {games.slice(0, 10).map((game) => (
            <tr key={game.date}>
              <td>{game.date}</td>
              <td>{game.opp}</td>
              <td className="tabular-nums">{game.pts}</td>
              <td className="tabular-nums">{game.min}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </aside>
  );
}

function SplitLine({
  label,
  split,
}: {
  label: string;
  split: { avg: number | null; hits: number; n: number };
}) {
  const record = split.n > 0 && split.avg != null ? `${split.hits}/${split.n}` : "—";
  return (
    <div>
      <dt>{label}</dt>
      <dd className="tabular-nums">
        {split.avg ?? "—"} · {record}
      </dd>
    </div>
  );
}
