import { useState } from "react";
import type { GamePlayer, StatLine } from "./gamePlayers";
import { PlayerNameButton } from "./openPlayer";
import { ADVANCED_COLUMNS, AVERAGE_COLUMNS } from "./statColumns";

const ADVANCED_FIELD: Record<(typeof ADVANCED_COLUMNS)[number]["key"], string> = {
  usgPct: "usg_pct",
  efgPct: "efg_pct",
  tsPct: "ts_pct",
  astPct: "ast_pct",
  astTo: "ast_to",
  orebPct: "oreb_pct",
  drebPct: "dreb_pct",
  rebPct: "reb_pct",
  tovPct: "tov_pct",
  offRtg: "off_rtg",
  defRtg: "def_rtg",
  netRtg: "net_rtg",
  pie: "pie",
};

const SEASON_FIELD: Record<string, keyof StatLine> = {
  gp: "gp",
  min: "min",
  pts: "pts",
  reb: "reb",
  ast: "ast",
  stl: "stl",
  blk: "blk",
  tov: "tov",
  fgPct: "fg_pct",
  fg3m: "fg3m",
  fg3Pct: "fg3_pct",
  ftPct: "ft_pct",
};

function show(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  return String(value);
}

function seasonValue(player: GamePlayer, key: string): string {
  if (key === "pos") return show(player.position);
  const line = player.season;
  const stat = SEASON_FIELD[key];
  return line && stat ? show(line[stat]) : "—";
}

function advancedValue(player: GamePlayer, key: (typeof ADVANCED_COLUMNS)[number]["key"]): string {
  return show(player.advanced?.[ADVANCED_FIELD[key]] ?? null);
}

function sortNumber(player: GamePlayer, key: string, mode: "basic" | "advanced"): number {
  if (mode === "advanced") {
    const raw = advancedValue(player, key as (typeof ADVANCED_COLUMNS)[number]["key"]);
    const value = Number(raw);
    return Number.isFinite(value) ? value : -1;
  }
  const field = SEASON_FIELD[key];
  return field ? Number(player.season?.[field] ?? -1) : -1;
}

export function PlayerStatTable({ players }: { players: GamePlayer[] }) {
  const [mode, setMode] = useState<"basic" | "advanced">("basic");
  const [sortKey, setSortKey] = useState("pts");
  const columns = mode === "basic" ? AVERAGE_COLUMNS : ADVANCED_COLUMNS;
  const sorted = [...players].sort((a, b) => {
    if (sortKey === "name") return a.name.localeCompare(b.name);
    return sortNumber(b, sortKey, mode) - sortNumber(a, sortKey, mode);
  });

  function selectMode(next: "basic" | "advanced") {
    setMode(next);
    setSortKey(next === "basic" ? "pts" : "usgPct");
  }

  return (
    <div data-testid="player-stat-table" className="space-y-3">
      <div className="flex justify-center">
        <div role="group" aria-label="Stat view" className="flex rounded-full bg-c2 p-1">
          {(["basic", "advanced"] as const).map((id) => {
            const selected = mode === id;
            return (
              <button
                key={id}
                type="button"
                aria-pressed={selected}
                className={`rounded-full px-4 py-1.5 text-[14px] font-semibold transition-colors ${
                  selected ? "bg-[var(--white)] text-c1" : "text-c3 hover:text-c4"
                }`}
                onClick={() => selectMode(id)}
              >
                {id === "basic" ? "Basic" : "Advanced"}
              </button>
            );
          })}
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-[14px]">
          <thead className="text-c3">
            <tr>
              <th className="sticky left-0 bg-c2 px-2 py-1" scope="col">
                <button type="button" onClick={() => setSortKey("name")}>
                  Player
                </button>
              </th>
              {columns.map((column) => (
                <th key={column.key} className="px-2 py-1 text-right" scope="col">
                  <button type="button" onClick={() => setSortKey(column.key)}>
                    {column.label}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sorted.map((player) => (
              <tr key={player.player_key} className="border-t border-line">
                <th className="sticky left-0 bg-c2 px-2 py-1 font-medium text-c3" scope="row">
                  <PlayerNameButton name={player.name} />
                </th>
                {mode === "basic"
                  ? AVERAGE_COLUMNS.map((column) => (
                      <td key={column.key} className="px-2 py-1 text-right tabular-nums text-c3">
                        {seasonValue(player, column.key)}
                      </td>
                    ))
                  : ADVANCED_COLUMNS.map((column) => (
                      <td key={column.key} className="px-2 py-1 text-right tabular-nums text-c3">
                        {advancedValue(player, column.key)}
                      </td>
                    ))}
              </tr>
            ))}
          </tbody>
        </table>
        <p className="sr-only">Sorted by {sortKey}</p>
      </div>
    </div>
  );
}
