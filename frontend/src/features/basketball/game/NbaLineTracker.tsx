import { useState } from "react";
import type { ApiNbaOddsLinesBook } from "@/shared/lib/api";
import { useNbaGameLines } from "../hooks/useNbaGameLines";
import {
  buildLineTracker,
  pickTrackerBook,
  type TrackerBookLines,
} from "../lib/nbaLineTracker";
import type { GameDetail } from "../lib/types";
import { ClosingLinesBoard } from "./ClosingLinesBoard";
import { NBA_BOARD_FLUSH } from "./nbaGameLayout";
import { NbaOddsBookTable } from "./NbaOddsBookTable";
import {
  formatSportsbook,
  rowsFromClosingBooks,
} from "./nbaOddsTableRows";

function linesFromBook(book: ApiNbaOddsLinesBook): TrackerBookLines | null {
  const latest = book.latest;
  if (!latest) return null;
  return {
    sportsbook: book.sportsbook,
    homeSpread: latest.home.spread?.line ?? null,
    awaySpread: latest.away.spread?.line ?? null,
    total: latest.away.total?.line ?? latest.home.total?.line ?? null,
    homeMoney: latest.home.moneyline,
    awayMoney: latest.away.moneyline,
  };
}

export function NbaLineTracker({ detail }: { detail: GameDetail }) {
  const linesQuery = useNbaGameLines(detail);
  const [compareOpen, setCompareOpen] = useState(false);
  const books = linesQuery.data?.books ?? [];
  const trackerBooks = books
    .map(linesFromBook)
    .filter((book): book is TrackerBookLines => book != null);
  const picked = pickTrackerBook(trackerBooks);
  const model = picked
    ? buildLineTracker({
        away: detail.away.abbrev,
        home: detail.home.abbrev,
        status: detail.status,
        awayScore: detail.away.score,
        homeScore: detail.home.score,
        period: detail.latestPlay?.period ?? null,
        clock: detail.latestPlay?.clock ?? null,
        lines: picked,
      })
    : null;
  const compareCount = books.filter((book) => book.latest).length;
  const scoresKnown = detail.away.score != null && detail.home.score != null;

  return (
    <ClosingLinesBoard
      testId="nba-line-tracker"
      boardClass={NBA_BOARD_FLUSH}
      pending={linesQuery.isPending}
      model={model}
      sportsbook={picked?.sportsbook ?? null}
      bookLabel={picked ? formatSportsbook(picked.sportsbook) : null}
      scoresKnown={scoresKnown}
      spreadClamp={20}
      compareCount={compareCount}
      compareOpen={compareOpen}
      onToggleCompare={() => setCompareOpen((open) => !open)}
      compareTable={
        <NbaOddsBookTable
          detail={detail}
          rowsForMarket={(market) => rowsFromClosingBooks(books, market)}
        />
      }
    />
  );
}
