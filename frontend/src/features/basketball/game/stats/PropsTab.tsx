import type { ApiNbaPropBoardRow } from "@/shared/lib/api";
import { useBoardForGame } from "@/features/basketball/hooks/useBoardForGame";
import { usePropSide } from "@/features/nba/hooks/usePropSide";
import { useClosingLines } from "../../hooks/useClosingLines";
import type { GameDetailBoxScorePlayer, GameStatus } from "../../lib/types";
import { lineMove, playerStat, sideResult } from "./closingLines";
import { FormBars } from "./FormBars";
import { PlayerNameButton } from "./openPlayer";
import { HitCountCell } from "./HitCountCell";
import { KeyPropsCard } from "./KeyPropsCard";
import { OutTonightBanner } from "./OutTonightBanner";
import { PropCard } from "./PropCard";

export function PropsTab({
  espnEventId,
  status,
  injuries,
  gameDate = null,
  players = [],
  columns = [],
}: {
  espnEventId: string;
  status: GameStatus;
  injuries: { name: string; status: string }[];
  gameDate?: string | null;
  players?: GameDetailBoxScorePlayer[];
  columns?: string[];
}) {
  const query = useBoardForGame(espnEventId, status);
  const closing = useClosingLines(gameDate, status !== "scheduled");
  const [side, setSide] = usePropSide();
  if (status !== "scheduled") {
    const final = status === "final";
    const rows = (closing.data ?? []).filter((row) => row.book === "prizepicks" && row.closing);
    return (
      <div data-testid="nba-closing-props" className="space-y-2 text-[14px] text-c3">
        {rows.length === 0 ? <p>No closing line.</p> : null}
        <ul>
          {rows.map((row) => {
            const player = players.find(
              (item) => item.name.trim().toLowerCase() === (row.subject_name ?? "").trim().toLowerCase(),
            );
            const stat = player ? playerStat(columns, player.values, row.market_raw) : null;
            const result =
              final && (row.side === "over" || row.side === "under")
                ? sideResult(stat, row.closing?.line ?? null, row.side)
                : null;
            return (
              <li key={`${row.subject_name}-${row.market_raw}-${row.side}`}>
                {row.subject_name} {lineMove(row.open?.line ?? null, row.closing?.line ?? null)}
                {row.closing?.price_american != null ? ` ${row.closing.price_american}` : ""}
                {result ? ` ${result}` : ""}
              </li>
            );
          })}
        </ul>
      </div>
    );
  }
  const out = new Set(
    injuries
      .filter((injury) => injury.status.toUpperCase() === "OUT")
      .map((injury) => injury.name),
  );
  const rows = (query.data?.rows ?? []).filter((row) => row.side === side);

  if (query.isPending) {
    return <p className="text-[14px] text-c3">Loading props…</p>;
  }
  if (query.isError) {
    return <p className="text-[14px] text-c3">Props are unavailable.</p>;
  }

  return (
    <div data-testid="nba-props-tab" className="space-y-3">
      <div role="group" aria-label="Over or under">
        {(["over", "under"] as const).map((choice) => (
          <button
            key={choice}
            type="button"
            aria-pressed={side === choice}
            className={`px-3 py-1 text-sm capitalize ${side === choice ? "text-c4" : "text-c3"}`}
            onClick={() => setSide(choice)}
          >
            {choice}
          </button>
        ))}
      </div>
      <OutTonightBanner names={[...out]} />
      <KeyPropsCard rows={rows} />
      <div className="space-y-2 md:hidden">
        {rows.map((row) => (
          <PropCard key={rowKey(row)} row={row} dimmed={out.has(row.player_name)} />
        ))}
      </div>
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full text-left text-[14px] text-c3">
          <thead>
            <tr>
              {["Player", "Prop", "Line", "L10", "Avg", "Opp", "Books"].map((label) => (
                <th key={label} className="px-2 py-1 font-medium" scope="col">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr
                key={rowKey(row)}
                className={out.has(row.player_name) ? "opacity-40" : undefined}
              >
                <th className="px-2 py-1 font-medium" scope="row">
                  <PlayerNameButton
                    name={row.player_name}
                    extra={{
                      stat: row.stat,
                      line: row.line,
                      opponent: row.opponent_abbrev ?? undefined,
                      side: row.home_away ?? undefined,
                    }}
                  />
                </th>
                <td className="px-2 py-1">{row.market_label}</td>
                <td className="px-2 py-1 tabular-nums">{row.line}</td>
                <td className="px-2 py-1">
                  <HitCountCell count={row.hits_l10} />
                  <FormBars games={row.last10} line={row.line} side={row.side} />
                </td>
                <td className="px-2 py-1 tabular-nums">{row.l10_avg ?? "—"}</td>
                <td className="px-2 py-1">{row.opp_def_label ?? "—"}</td>
                <td className="px-2 py-1 tabular-nums">{row.books.length + 1}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function rowKey(row: ApiNbaPropBoardRow): string {
  return `${row.player_key ?? row.player_name}-${row.stat}-${row.line}-${row.side}`;
}
