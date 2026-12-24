import type { ApiPropBoardRow } from "@/shared/lib/api";

export type NbaPropBoardSortKey =
  | "player"
  | "line"
  | "odds"
  | "fp"
  | "ip"
  | "avg"
  | "l5"
  | "l10"
  | "l15"
  | "h2h";

export type NbaPropBoardSort = {
  key: NbaPropBoardSortKey;
  direction: "asc" | "desc";
};

export const BOOK_CHIP_ORDER = [
  "prophetx",
  "novig",
  "pinnacle",
  "draftkings",
  "fanduel",
  "kalshi",
  "polymarket",
  "bovada",
  "prizepicks",
  "underdog",
] as const;

export const NBA_BOOK_CHIP_ORDER = [
  "prophetx",
  "novig",
  "pinnacle",
  "draftkings",
  "fanduel",
  "kalshi",
  "polymarket",
  "bovada",
  "hardrock",
  "fanatics",
  "betmgm",
  "betrivers",
  "thescore",
  "fliff",
  "prizepicks",
  "underdog",
] as const;

export function orderedNbaBoardBooks(
  books: ApiPropBoardRow["books"],
): ApiPropBoardRow["books"] {
  const rank = new Map<string, number>(
    NBA_BOOK_CHIP_ORDER.map((book, index) => [book, index]),
  );
  return [...books].sort((a, b) => {
    const aRank = rank.get(a.book) ?? NBA_BOOK_CHIP_ORDER.length;
    const bRank = rank.get(b.book) ?? NBA_BOOK_CHIP_ORDER.length;
    if (aRank !== bRank) return aRank - bRank;
    return a.book.localeCompare(b.book);
  });
}

function compareNullableNumber(
  a: number | null | undefined,
  b: number | null | undefined,
  direction: "asc" | "desc",
): number {
  if (a == null && b == null) return 0;
  // Null enrichments always park last, including when the column is reversed.
  if (a == null) return 1;
  if (b == null) return -1;
  const delta = a - b;
  return direction === "asc" ? delta : -delta;
}

function compareNullableDate(
  a: string | null | undefined,
  b: string | null | undefined,
): number {
  if (a == null && b == null) return 0;
  if (a == null) return 1;
  if (b == null) return -1;
  return a.localeCompare(b);
}

function firstOddsAmerican(row: ApiPropBoardRow): number | null {
  const quote = orderedNbaBoardBooks(row.books).find((book) => book.american != null);
  return quote?.american ?? null;
}

export function compareNbaPropBoardDefault(
  a: ApiPropBoardRow,
  b: ApiPropBoardRow,
): number {
  const start = compareNullableDate(a.game_start_at, b.game_start_at);
  if (start !== 0) return start;
  const name = a.player_name.localeCompare(b.player_name);
  if (name !== 0) return name;
  const stat = a.stat.localeCompare(b.stat);
  if (stat !== 0) return stat;
  const side = compareBoardSide(a.side, b.side);
  if (side !== 0) return side;
  return compareNullableNumber(a.line, b.line, "asc");
}

const BOARD_SIDE_ORDER: Record<string, number> = {
  win: 0,
  cover: 1,
  over: 2,
  under: 3,
};

function compareBoardSide(a: string, b: string): number {
  const aRank = BOARD_SIDE_ORDER[a];
  const bRank = BOARD_SIDE_ORDER[b];
  if (aRank != null && bRank != null && aRank !== bRank) return aRank - bRank;
  if (aRank != null && bRank == null) return -1;
  if (aRank == null && bRank != null) return 1;
  return a.localeCompare(b);
}

function columnValue(
  row: ApiPropBoardRow,
  key: NbaPropBoardSortKey,
): number | string | null {
  switch (key) {
    case "player":
      return row.player_name;
    case "line":
      return row.line;
    case "odds":
      return firstOddsAmerican(row);
    case "fp":
      return row.fair_pct;
    case "ip":
      return row.ip_pct;
    case "avg":
      return "season_avg" in row ? row.season_avg : null;
    case "l5":
      return row.hit_l5;
    case "l10":
      return row.hit_l10;
    case "l15":
      return row.hit_l15;
    case "h2h":
      return row.hit_h2h;
  }
}

export function sortNbaPropBoardRows(
  rows: ApiPropBoardRow[],
  sort: NbaPropBoardSort | null,
): ApiPropBoardRow[] {
  return [...rows].sort((a, b) => {
    if (sort) {
      const aValue = columnValue(a, sort.key);
      const bValue = columnValue(b, sort.key);
      if (typeof aValue === "string" || typeof bValue === "string") {
        const aName = typeof aValue === "string" ? aValue : "";
        const bName = typeof bValue === "string" ? bValue : "";
        const name = aName.localeCompare(bName);
        if (name !== 0) return sort.direction === "asc" ? name : -name;
      } else {
        const numeric = compareNullableNumber(aValue, bValue, sort.direction);
        if (numeric !== 0) return numeric;
      }
    }
    return compareNbaPropBoardDefault(a, b);
  });
}
