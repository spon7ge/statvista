import { GameSection } from "@/shared/ui/GameSection";
import type { ApiNbaOddsLinesBook } from "@/shared/lib/api";
import { NBA_BOARD } from "./nbaGameLayout";
import type { NbaOddsBookBoardView } from "../lib/nbaOddsBoard";
import type { GameDetail } from "../lib/types";
import { NbaOddsBookTable } from "./NbaOddsBookTable";
import { rowsFromCurrentBoards } from "./nbaOddsTableRows";

type Props = {
  detail: Pick<GameDetail, "away" | "home">;
  boards: NbaOddsBookBoardView[];
  isPending?: boolean;
  lines?: ApiNbaOddsLinesBook[] | null;
};

function formatAsOf(asOf: string | null): string | null {
  if (!asOf) return null;
  const timestamp = new Date(asOf);
  if (Number.isNaN(timestamp.getTime())) return asOf;
  return timestamp.toLocaleTimeString("en-US", {
    timeZone: "America/Los_Angeles",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function NbaGameOddsBoard({
  detail,
  boards,
  isPending,
  lines,
}: Props) {
  const asOf = formatAsOf(boards[0]?.asOf ?? null);
  const hasRows =
    rowsFromCurrentBoards(boards, "spread", lines).length > 0 ||
    rowsFromCurrentBoards(boards, "total", lines).length > 0 ||
    rowsFromCurrentBoards(boards, "money", lines).length > 0;

  return (
    <GameSection data-testid="nba-game-odds-board" className={NBA_BOARD}>
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="font-semibold text-c3">Odds</h2>
        {asOf ? (
          <p className="text-right text-xs text-muted">Odds as of {asOf}</p>
        ) : null}
      </div>
      {isPending ? (
        <p className="text-[18px] text-c3">Loading odds…</p>
      ) : !hasRows ? (
        <p className="text-[18px] text-c3">Odds unavailable</p>
      ) : (
        <NbaOddsBookTable
          detail={detail}
          rowsForMarket={(market) => rowsFromCurrentBoards(boards, market, lines)}
        />
      )}
    </GameSection>
  );
}
