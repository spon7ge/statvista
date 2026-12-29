import { useState } from "react";
import type { ApiNbaOddsLinesBook } from "@/shared/lib/api";
import { ClosingLinesBoard } from "@/features/basketball/game/ClosingLinesBoard";
import { NbaOddsBookTable } from "@/features/basketball/game/NbaOddsBookTable";
import {
  formatSportsbook,
  rowsFromClosingBooks,
} from "@/features/basketball/game/nbaOddsTableRows";
import {
  buildLineTracker,
  pickTrackerBook,
  type TrackerBookLines,
} from "@/features/basketball/lib/nbaLineTracker";
import { useMlbGameLines } from "../hooks/useMlbGameLines";
import { MLB_BOARD_FLUSH } from "./mlbGameLayout";
import type { MlbGameDetailView } from "../lib/types";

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

export function MlbLineTracker({ detail }: { detail: MlbGameDetailView }) {
  const linesQuery = useMlbGameLines(detail);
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
        period: null,
        clock: null,
        lines: picked,
        league: "mlb",
      })
    : null;
  const compareCount = books.filter((book) => book.latest).length;
  const scoresKnown = detail.away.score != null && detail.home.score != null;

  return (
    <ClosingLinesBoard
      testId="mlb-line-tracker"
      boardClass={MLB_BOARD_FLUSH}
      pending={linesQuery.isPending}
      model={model}
      sportsbook={picked?.sportsbook ?? null}
      bookLabel={picked ? formatSportsbook(picked.sportsbook) : null}
      scoresKnown={scoresKnown}
      spreadClamp={5}
      compareCount={compareCount}
      compareOpen={compareOpen}
      onToggleCompare={() => setCompareOpen((open) => !open)}
      compareTable={
        <NbaOddsBookTable
          detail={detail}
          bookTestIdPrefix="mlb-odds-book"
          rowsForMarket={(market) => rowsFromClosingBooks(books, market)}
        />
      }
    />
  );
}
