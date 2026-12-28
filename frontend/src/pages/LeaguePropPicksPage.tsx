import { useMemo, useState } from "react";
import { excludeStartedPropRows, usePregameNow } from "@/shared/lib/pregameProps";
import { useSearchParams } from "react-router-dom";
import { CHROME_PAGE_X } from "@/app/layouts/chrome";
import { useWnbaPropBoard } from "@/features/basketball/hooks/useWnbaPropBoard";
import { WnbaPropPicksFilters } from "@/features/basketball/league/WnbaPropPicksFilters";
import { WnbaPropPicksHeader } from "@/features/basketball/league/WnbaPropPicksHeader";
import { WnbaPropPicksTable } from "@/features/basketball/league/WnbaPropPicksTable";
import { bookDisplayName } from "@/features/basketball/lib/wnbaBookLabels";
import {
  collectWnbaBoardGameOptions,
  collectWnbaBoardPropositionOptions,
  filterWnbaPropBoardRows,
  type WnbaHitRateWindow,
  type WnbaPropBoardSide,
} from "@/features/basketball/league/filterWnbaPropBoard";
import { BOOK_CHIP_ORDER } from "@/features/basketball/league/sortWnbaPropBoard";
import {
  collectBoardBookCountOptions,
  defaultSelectedBookCounts,
} from "@/features/props/boardBookCount";

const BOOK_OPTIONS = BOOK_CHIP_ORDER.map((value) => ({
  value,
  label: bookDisplayName(value),
}));

export function LeaguePropPicksPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const bookParam = searchParams.get("book");
  const book = bookParam ?? "prizepicks";
  const { data, isLoading, isError } = useWnbaPropBoard(book);
  const [query, setQuery] = useState("");
  const [selectedMarkets, setSelectedMarkets] = useState<Set<string>>(
    () => new Set(),
  );
  const [selectedSides, setSelectedSides] = useState<Set<WnbaPropBoardSide>>(
    () => new Set(),
  );
  const [selectedGames, setSelectedGames] = useState<Set<string>>(
    () => new Set(),
  );
  const [selectedBookCounts, setSelectedBookCounts] = useState<Set<string>>(
    defaultSelectedBookCounts,
  );
  const [hitRate, setHitRate] = useState<WnbaHitRateWindow | null>(null);

  const now = usePregameNow();
  const rows = useMemo(
    () => excludeStartedPropRows(data?.rows ?? [], now),
    [data?.rows, now],
  );
  const markets = useMemo(() => collectWnbaBoardPropositionOptions(rows), [rows]);
  const games = useMemo(() => collectWnbaBoardGameOptions(rows), [rows]);
  const bookCounts = useMemo(() => collectBoardBookCountOptions(rows), [rows]);
  const filtered = useMemo(
    () =>
      filterWnbaPropBoardRows(rows, {
        query,
        markets: selectedMarkets,
        sides: selectedSides,
        games: selectedGames,
        bookCounts: selectedBookCounts,
      }),
    [
      rows,
      query,
      selectedMarkets,
      selectedSides,
      selectedGames,
      selectedBookCounts,
    ],
  );

  function selectBook(next: Set<string>) {
    const chosen = [...next][0];
    const params = new URLSearchParams(searchParams);
    if (!chosen || chosen === "prizepicks") params.delete("book");
    else params.set("book", chosen);
    setSearchParams(params, { replace: true });
  }

  function clearFilters() {
    setQuery("");
    setSelectedMarkets(new Set());
    setSelectedSides(new Set());
    setSelectedGames(new Set());
    setSelectedBookCounts(new Set());
    setHitRate(null);
    selectBook(new Set());
  }

  const showBoardError = isError && !data;
  const showBoardFilters = !isLoading && !showBoardError;

  return (
    <div className="space-y-0 pb-8">
      <section
        className={`max-w-6xl space-y-6 pb-16 sm:pb-20 ${CHROME_PAGE_X}`}
      >
        <WnbaPropPicksHeader oddsAsOf={data?.rows.length ? data.odds_as_of : null}>
          {showBoardFilters ? (
            <WnbaPropPicksFilters
              tone="pill"
              query={query}
              onQueryChange={setQuery}
              onClear={clearFilters}
              markets={markets}
              selectedMarkets={selectedMarkets}
              onMarketsChange={setSelectedMarkets}
              selectedSides={selectedSides}
              onSidesChange={(next) =>
                setSelectedSides(
                  new Set(
                    [...next].filter(
                      (side): side is WnbaPropBoardSide =>
                        side === "over" || side === "under",
                    ),
                  ),
                )
              }
              books={BOOK_OPTIONS}
              selectedBooks={new Set([book])}
              onBooksChange={selectBook}
              games={games}
              selectedGames={selectedGames}
              onGamesChange={setSelectedGames}
              bookCounts={bookCounts}
              selectedBookCounts={selectedBookCounts}
              onBookCountsChange={setSelectedBookCounts}
              hitRate={hitRate}
              onHitRateChange={setHitRate}
            />
          ) : null}
        </WnbaPropPicksHeader>
        <WnbaPropPicksTable
          rows={filtered}
          isLoading={isLoading}
          isError={showBoardError}
          hitRateWindow={hitRate}
        />
      </section>
    </div>
  );
}
