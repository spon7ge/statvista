import { useState } from "react";
import type { GamePlayer, StatLine } from "./gamePlayers";
import { PlayerNameButton } from "./openPlayer";
import { ADVANCED_COLUMNS, AVERAGE_COLUMNS, FORM_COLUMNS, formMark } from "./statColumns";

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

function formCell(player: GamePlayer, key: (typeof FORM_COLUMNS)[number]["key"]) {
  const field = key === "fg3m" ? "fg3m" : key;
  const recent = player.l10?.[field] ?? null;
  const season = player.season?.[field] ?? null;
  const mark = formMark(recent, season);
  return (
    <span className="tabular-nums">
      {show(recent)}
      {mark === "up" ? " ▲" : mark === "down" ? " ▼" : ""}
    </span>
  );
}

export function PlayerStatTable({ players }: { players: GamePlayer[] }) {
  const [sortKey, setSortKey] = useState("pts");
  const sorted = [...players].sort((a, b) => {
    if (sortKey === "name") return a.name.localeCompare(b.name);
    const field = SEASON_FIELD[sortKey];
    const left = field ? Number(a.season?.[field] ?? -1) : -1;
    const right = field ? Number(b.season?.[field] ?? -1) : -1;
    return right - left;
  });

  return (
    <div className="overflow-x-auto" data-testid="player-stat-table">
      <table className="w-full border-collapse text-left text-[14px]">
        <thead className="text-c3">
          <tr>
            <th className="sticky left-0 bg-c2 px-2 py-1" scope="col">
              <button type="button" onClick={() => setSortKey("name")}>
                Player
              </button>
            </th>
            {AVERAGE_COLUMNS.map((column) => (
              <th key={column.key} className="px-2 py-1 text-right" scope="col">
                <button type="button" onClick={() => setSortKey(column.key)}>
                  {column.label}
                </button>
              </th>
            ))}
            {FORM_COLUMNS.map((column) => (
              <th key={`l10-${column.key}`} className="px-2 py-1 text-right" scope="col">
                L10 {column.label}
              </th>
            ))}
            {ADVANCED_COLUMNS.map((column) => (
              <th key={column.key} className="px-2 py-1 text-right" scope="col">
                {column.label}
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
              {AVERAGE_COLUMNS.map((column) => (
                <td key={column.key} className="px-2 py-1 text-right tabular-nums text-c3">
                  {seasonValue(player, column.key)}
                </td>
              ))}
              {FORM_COLUMNS.map((column) => (
                <td key={`l10-${column.key}`} className="px-2 py-1 text-right text-c3">
                  {formCell(player, column.key)}
                </td>
              ))}
              {ADVANCED_COLUMNS.map((column) => (
                <td key={column.key} className="px-2 py-1 text-right tabular-nums text-c3">
                  {show(player.advanced?.[ADVANCED_FIELD[column.key]] ?? null)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="sr-only">Sorted by {sortKey}</p>
    </div>
  );
}
