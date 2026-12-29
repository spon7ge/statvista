import { useState } from "react";
import type { ApiNbaOddsLinesBook } from "@/shared/lib/api";
import { ClosingLinesBoard } from "@/features/basketball/game/ClosingLinesBoard";
import { NbaOddsBookTable } from "@/features/basketball/game/NbaOddsBookTable";
import {
  formatSportsbook,
  rowsFromClosingBooks,
} from "@/features/basketball/game/nbaOddsTableRows";
import { useNflGameLines } from "../hooks/useNflGameLines";
import {
  buildLineTracker,
  pickTrackerBook,
  type TrackerBookLines,
} from "../lib/nflLineTracker";
import { NFL_BOARD_FLUSH } from "./nflGameLayout";
import type { NflGameDetail } from "./types";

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

function gameClock(detail: NflGameDetail): {
  period: number | null;
  clock: string | null;
} {
  const point = detail.winProbability?.timeline.at(-1);
  if (point) return { period: point.period, clock: point.clock };
  const play = detail.scoringPlays.at(-1);
  if (play) return { period: play.period, clock: play.clock };
  return { period: null, clock: null };
}

export function NflLineTracker({ detail }: { detail: NflGameDetail }) {
  const linesQuery = useNflGameLines(detail);
  const [compareOpen, setCompareOpen] = useState(false);
  const books = linesQuery.data?.books ?? [];
  const trackerBooks = books
    .map(linesFromBook)
    .filter((book): book is TrackerBookLines => book != null);
  const picked = pickTrackerBook(trackerBooks);
  const clock = gameClock(detail);
  const model = picked
    ? buildLineTracker({
        away: detail.away.abbrev,
        home: detail.home.abbrev,
        status: detail.status,
        awayScore: detail.away.score,
        homeScore: detail.home.score,
        period: clock.period,
        clock: clock.clock,
        lines: picked,
        league: "nfl",
      })
    : null;
  const compareCount = books.filter((book) => book.latest).length;
  const scoresKnown = detail.away.score != null && detail.home.score != null;

  return (
    <ClosingLinesBoard
      testId="nfl-line-tracker"
      boardClass={NFL_BOARD_FLUSH}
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
          bookTestIdPrefix="nfl-odds-book"
          rowsForMarket={(market) => rowsFromClosingBooks(books, market)}
        />
      }
    />
  );
}
