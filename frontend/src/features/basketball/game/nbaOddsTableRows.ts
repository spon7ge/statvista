import type { ApiNbaOddsLinesBook } from "@/shared/lib/api";
import {
  bestPriceKeys,
  openingCaption,
  type TrackerMarket,
} from "../lib/nbaLineTracker";

export type OddsMarket = "spread" | "total" | "money";

export type OddsTableCell = {
  line: number | null;
  price: number | null;
  openLine: number | null;
  openPrice: number | null;
};

export type OddsTableRow = {
  sportsbook: string;
  away: OddsTableCell;
  home: OddsTableCell;
};

export const SPORTSBOOK_LABELS: Record<string, string> = {
  bovada: "Bovada",
  draftkings: "DraftKings",
  fanduel: "FanDuel",
  kalshi: "Kalshi",
  novig: "Novig",
  pinnacle: "Pinnacle",
  polymarket: "Polymarket",
  prizepicks: "PrizePicks",
  prophetx: "ProphetX",
  underdog: "Underdog",
  hardrock: "Hard Rock Bet",
  fanatics: "Fanatics",
  betmgm: "BetMGM",
  betrivers: "BetRivers",
  thescore: "theScore Bet",
  fliff: "Fliff",
};

export function formatSportsbook(
  sportsbook: string | null | undefined,
): string | null {
  const raw = sportsbook?.trim();
  if (!raw) return null;
  return SPORTSBOOK_LABELS[raw.toLowerCase()] ?? raw[0].toUpperCase() + raw.slice(1);
}

function emptyCell(): OddsTableCell {
  return { line: null, price: null, openLine: null, openPrice: null };
}

function cellFromBoard(
  board: OddsBoardLike,
  market: OddsMarket,
  side: "away" | "home",
): OddsTableCell {
  const row = board.rows.find((entry) => entry.side === side);
  if (!row) return emptyCell();
  if (market === "money") {
    return {
      line: null,
      price: row.money.kind === "money" ? row.money.price : null,
      openLine: null,
      openPrice: null,
    };
  }
  if (market === "spread") {
    return {
      line: row.spread.kind === "spread" ? (row.spread.line ?? null) : null,
      price: row.spread.kind === "spread" ? row.spread.price : null,
      openLine: null,
      openPrice: null,
    };
  }
  return {
    line: row.total.kind === "total" ? (row.total.line ?? null) : null,
    price: row.total.kind === "total" ? row.total.price : null,
    openLine: null,
    openPrice: null,
  };
}

function applyOpen(
  cell: OddsTableCell,
  open: ApiNbaOddsLinesBook["open"],
  market: OddsMarket,
  side: "away" | "home",
): OddsTableCell {
  if (!open) return cell;
  const boardSide = open[side];
  if (market === "money") {
    return { ...cell, openPrice: boardSide.moneyline, openLine: null };
  }
  if (market === "spread") {
    return {
      ...cell,
      openLine: boardSide.spread?.line ?? null,
      openPrice: boardSide.spread?.price ?? null,
    };
  }
  return {
    ...cell,
    openLine: boardSide.total?.line ?? null,
    openPrice: boardSide.total?.price ?? null,
  };
}

type OddsBoardTile = {
  kind: string;
  price: number | null;
  line?: number | null;
  side?: "over" | "under";
};

type OddsBoardLike = {
  sportsbook: string;
  rows: Array<{
    side: "away" | "home";
    money: OddsBoardTile;
    spread: OddsBoardTile;
    total: OddsBoardTile;
  }>;
};

export function rowsFromCurrentBoards(
  boards: OddsBoardLike[],
  market: OddsMarket,
  lines: ApiNbaOddsLinesBook[] | null | undefined,
): OddsTableRow[] {
  const openByBook = new Map(
    (lines ?? []).map((book) => [book.sportsbook, book.open]),
  );
  return boards
    .map((board) => {
      const away = applyOpen(
        cellFromBoard(board, market, "away"),
        openByBook.get(board.sportsbook) ?? null,
        market,
        "away",
      );
      const home = applyOpen(
        cellFromBoard(board, market, "home"),
        openByBook.get(board.sportsbook) ?? null,
        market,
        "home",
      );
      return { sportsbook: board.sportsbook, away, home };
    })
    .filter((row) => rowHasMarket(row, market));
}

function cellFromLines(
  board: NonNullable<ApiNbaOddsLinesBook["latest"]>,
  market: OddsMarket,
  side: "away" | "home",
): OddsTableCell {
  const boardSide = board[side];
  if (market === "money") {
    return {
      line: null,
      price: boardSide.moneyline,
      openLine: null,
      openPrice: null,
    };
  }
  if (market === "spread") {
    return {
      line: boardSide.spread?.line ?? null,
      price: boardSide.spread?.price ?? null,
      openLine: null,
      openPrice: null,
    };
  }
  return {
    line: boardSide.total?.line ?? null,
    price: boardSide.total?.price ?? null,
    openLine: null,
    openPrice: null,
  };
}

export function rowsFromClosingBooks(
  books: ApiNbaOddsLinesBook[],
  market: OddsMarket,
): OddsTableRow[] {
  return books
    .filter((book) => book.latest)
    .map((book) => {
      const latest = book.latest!;
      return {
        sportsbook: book.sportsbook,
        away: applyOpen(
          cellFromLines(latest, market, "away"),
          book.open,
          market,
          "away",
        ),
        home: applyOpen(
          cellFromLines(latest, market, "home"),
          book.open,
          market,
          "home",
        ),
      };
    })
    .filter((row) => rowHasMarket(row, market));
}

export function rowHasMarket(row: OddsTableRow, market: OddsMarket): boolean {
  if (market === "money") {
    return row.away.price != null || row.home.price != null;
  }
  return row.away.line != null || row.home.line != null;
}

export function firstMarketWithData(
  hasSpread: boolean,
  hasTotal: boolean,
  hasMoney: boolean,
): OddsMarket {
  if (hasSpread) return "spread";
  if (hasTotal) return "total";
  if (hasMoney) return "money";
  return "spread";
}

export function bestBooksForSide(
  rows: OddsTableRow[],
  market: OddsMarket,
  side: "away" | "home",
): Set<string> {
  const trackerMarket: TrackerMarket =
    market === "spread"
      ? "spread"
      : market === "money"
        ? "money"
        : side === "away"
          ? "total-over"
          : "total-under";
  return new Set(
    bestPriceKeys(
      trackerMarket,
      rows.map((row) => ({
        book: row.sportsbook,
        line: row[side].line,
        price: row[side].price,
      })),
    ),
  );
}

export function captionForCell(
  cell: OddsTableCell,
  market: OddsMarket,
): string | null {
  return openingCaption(
    { line: cell.line, price: cell.price },
    cell.openLine != null || cell.openPrice != null
      ? { line: cell.openLine, price: cell.openPrice }
      : null,
    { signed: market === "spread" },
  );
}
