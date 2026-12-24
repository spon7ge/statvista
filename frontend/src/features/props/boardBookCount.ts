export type BoardBookChip = {
  book: string;
  american: number | null;
  line?: number | null;
};

const PRIZEPICKS_POSTED_AMERICAN = -137;

/**
 * PrizePicks rows often omit an American. The board still paints -137, so
 * that chip counts as a book the same way the odds column does.
 */
function postedAmerican(book: string, american: number | null): number | null {
  if (book === "prizepicks") return PRIZEPICKS_POSTED_AMERICAN;
  return american;
}

function chipCounts(chip: BoardBookChip, line: number | null): boolean {
  if (postedAmerican(chip.book, chip.american) == null) return false;
  return chip.line == null || chip.line === line;
}

/** Anchor plus every other book the odds column would show for this row. */
export function boardBookCount(row: {
  line: number | null;
  books: readonly BoardBookChip[];
}): number {
  let others = 0;
  for (const chip of row.books) {
    if (chipCounts(chip, row.line)) others += 1;
  }
  return 1 + others;
}

export function collectBoardBookCountOptions(
  rows: readonly { line: number | null; books: readonly BoardBookChip[] }[],
): { value: string; label: string }[] {
  let max = 0;
  for (const row of rows) {
    const count = boardBookCount(row);
    if (count > max) max = count;
  }
  // Keep 10 through 14 available so the default selection is always on the menu.
  if (rows.length > 0) max = Math.max(max, 14);
  const options: { value: string; label: string }[] = [];
  for (let n = 1; n <= max; n += 1) {
    options.push({
      value: String(n),
      label: n === 1 ? "1 book" : `${n} books`,
    });
  }
  return options;
}

/** Props boards open on rows posted by ten through fourteen books. */
export function defaultSelectedBookCounts(): Set<string> {
  return new Set(["10", "11", "12", "13", "14"]);
}

export function rowMatchesBookCounts(
  row: { line: number | null; books: readonly BoardBookChip[] },
  bookCounts: Set<string> | undefined,
): boolean {
  if (!bookCounts || bookCounts.size === 0) return true;
  return bookCounts.has(String(boardBookCount(row)));
}
