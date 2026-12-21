import { useEffect, useId, useRef, useState } from "react";
import { IconChevron } from "@/shared/ui/Icons";
import type { NbaHitRateWindow, NbaPropositionOption } from "./filterNbaPropBoard";

type FilterOption = { value: string; label: string };
type FilterTone = "default" | "banner" | "pill";

type MultiSelectFilterProps = {
  label: string;
  options: FilterOption[];
  selected: Set<string>;
  onChange: (next: Set<string>) => void;
  tone?: FilterTone;
  /** One value at a time; click again to clear. */
  single?: boolean;
  /** With one value chosen, show that option's label instead of "(1)". */
  describeSelection?: boolean;
};

function MultiSelectFilter({
  label,
  options,
  selected,
  onChange,
  tone = "default",
  single = false,
  describeSelection = false,
}: MultiSelectFilterProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const listId = useId();
  const loneSelection =
    describeSelection && selected.size === 1
      ? options.find((opt) => selected.has(opt.value))
      : undefined;
  const selectedOption = single
    ? options.find((opt) => selected.has(opt.value))
    : loneSelection;
  const triggerLabel = selectedOption
    ? `${label} (${selectedOption.label})`
    : selected.size > 0
      ? `${label} (${selected.size})`
      : label;
  const onBanner = tone === "banner";
  const onPill = tone === "pill";

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  function toggle(value: string) {
    if (single) {
      onChange(selected.has(value) ? new Set() : new Set([value]));
      setOpen(false);
      return;
    }
    const next = new Set(selected);
    if (next.has(value)) next.delete(value);
    else next.add(value);
    onChange(next);
  }

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        onClick={() => setOpen((v) => !v)}
        className={
          onBanner
            ? `inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-[14px] font-semibold ${
                selected.size > 0
                  ? "bg-c2 text-c3"
                  : "bg-c4 text-c1 hover:bg-c2"
              }`
            : onPill
              ? `inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[14px] font-semibold transition-colors ${
                  selected.size > 0
                    ? "border-line bg-c2 text-c3"
                    : "border-line bg-c2 text-c3 hover:bg-c2 hover:text-c4"
                }`
              : `inline-flex items-center gap-1.5 rounded border px-2.5 py-1.5 text-[16px] font-medium transition-colors ${
                  selected.size > 0
                    ? "border-line bg-c2 text-c3"
                    : "border-line bg-transparent text-c3 hover:text-c4"
                }`
        }
      >
        {triggerLabel}
        <IconChevron
          className="size-3.5"
        />
      </button>
      {open ? (
        <ul
          id={listId}
          role="listbox"
          aria-label={label}
          aria-multiselectable={!single}
          className={
            onBanner
              ? "absolute top-full left-0 z-50 mt-1.5 max-h-56 min-w-[10rem] overflow-y-auto rounded border border-line bg-c2 py-1 shadow-lg"
              : "absolute top-full left-0 z-20 mt-1.5 max-h-56 min-w-[10rem] overflow-y-auto rounded border border-line bg-black py-0.5"
          }
        >
          {options.length === 0 ? (
            <li
              className={`px-2.5 py-1.5 text-[14px] ${
                onBanner ? "text-c3" : "text-c3"
              }`}
            >
              No options
            </li>
          ) : (
            options.map((opt) => {
              const checked = selected.has(opt.value);
              return (
                <li key={opt.value}>
                  <button
                    type="button"
                    role="option"
                    aria-selected={checked}
                    className={
                      onBanner
                        ? `flex w-full items-center gap-2 px-2.5 py-1.5 text-left text-[14px] ${
                            checked
                              ? "bg-c2 text-c3"
                              : "text-c3 hover:bg-c2"
                          }`
                        : "flex w-full items-center gap-2 px-2.5 py-1.5 text-left text-[16px] text-c3 hover:bg-c2"
                    }
                    onClick={() => toggle(opt.value)}
                  >
                    <span
                      className={`flex size-4 shrink-0 items-center justify-center rounded border text-[14px] ${
                        onBanner
                          ? checked
                            ? "border-c4 bg-c4 text-c3"
                            : "border-line bg-transparent text-transparent"
                          : checked
                            ? "border-line bg-c2 text-c3"
                            : "border-line bg-transparent text-transparent"
                      }`}
                      aria-hidden
                    >
                      ✓
                    </span>
                    <span>{opt.label}</span>
                  </button>
                </li>
              );
            })
          )}
        </ul>
      ) : null}
    </div>
  );
}

const SIDE_OPTIONS: FilterOption[] = [
  { value: "over", label: "Over" },
  { value: "under", label: "Under" },
];

const HIT_RATE_OPTIONS: FilterOption[] = [
  { value: "l5", label: "L5" },
  { value: "l10", label: "L10" },
  { value: "l15", label: "L15" },
];

export type NbaPropPicksFiltersProps = {
  query: string;
  onQueryChange: (query: string) => void;
  onClear: () => void;
  markets?: NbaPropositionOption[];
  selectedMarkets?: Set<string>;
  onMarketsChange?: (next: Set<string>) => void;
  selectedSides?: Set<string>;
  onSidesChange?: (next: Set<string>) => void;
  books?: NbaPropositionOption[];
  selectedBooks?: Set<string>;
  onBooksChange?: (next: Set<string>) => void;
  games?: NbaPropositionOption[];
  selectedGames?: Set<string>;
  onGamesChange?: (next: Set<string>) => void;
  bookCounts?: NbaPropositionOption[];
  selectedBookCounts?: Set<string>;
  onBookCountsChange?: (next: Set<string>) => void;
  hitRate?: NbaHitRateWindow | null;
  onHitRateChange?: (next: NbaHitRateWindow | null) => void;
  /** `banner` = white pills on green; `pill` = dark-page capsules; default = square. */
  tone?: FilterTone;
  /** Filters on the left, search on the right. */
  layout?: "inline" | "split";
  /** Defaults to Over/Under. Tennis passes Win/Cover/Over/Under. */
  sideOptions?: FilterOption[];
  /** Book treated as the unfiltered default. NBA stays on PrizePicks. */
  defaultBook?: string;
};

export function NbaPropPicksFilters({
  query,
  onQueryChange,
  onClear,
  markets = [],
  selectedMarkets = new Set(),
  onMarketsChange,
  selectedSides = new Set(),
  onSidesChange,
  books = [],
  selectedBooks = new Set(),
  onBooksChange,
  games = [],
  selectedGames = new Set(),
  onGamesChange,
  bookCounts = [],
  selectedBookCounts = new Set(),
  onBookCountsChange,
  hitRate = null,
  onHitRateChange,
  tone = "default",
  layout = "inline",
  sideOptions = SIDE_OPTIONS,
  defaultBook = "prizepicks",
}: NbaPropPicksFiltersProps) {
  const selectedBook = [...selectedBooks][0];
  const hasNonDefaultBook = Boolean(
    selectedBook && selectedBook !== defaultBook,
  );
  const hasActive =
    query.trim().length > 0 ||
    selectedMarkets.size > 0 ||
    selectedSides.size > 0 ||
    hasNonDefaultBook ||
    selectedGames.size > 0 ||
    selectedBookCounts.size > 0 ||
    hitRate != null;
  const onBanner = tone === "banner";
  const onPill = tone === "pill";
  const split = layout === "split";

  const gameControl =
    games.length > 0 ? (
      <MultiSelectFilter
        label="Game"
        tone={tone}
        options={games}
        selected={selectedGames}
        onChange={onGamesChange ?? (() => {})}
      />
    ) : null;

  const bookmakerControl = (
    <MultiSelectFilter
      label="Bookmaker"
      tone={tone}
      single
      options={books}
      selected={selectedBooks}
      onChange={onBooksChange ?? (() => {})}
    />
  );

  const bookCountControl =
    bookCounts.length > 0 ? (
      <MultiSelectFilter
        label="Books"
        tone={tone}
        describeSelection
        options={bookCounts}
        selected={selectedBookCounts}
        onChange={onBookCountsChange ?? (() => {})}
      />
    ) : null;

  const propositionControl =
    markets.length > 0 ? (
      <MultiSelectFilter
        label="Proposition"
        tone={tone}
        options={markets}
        selected={selectedMarkets}
        onChange={onMarketsChange ?? (() => {})}
      />
    ) : null;

  const sideControl = (
    <MultiSelectFilter
      label="Over/Under"
      tone={tone}
      options={sideOptions}
      selected={selectedSides}
      onChange={onSidesChange ?? (() => {})}
    />
  );

  const hitRateControl = (
    <MultiSelectFilter
      label="Hit rate"
      tone={tone}
      single
      options={HIT_RATE_OPTIONS}
      selected={hitRate ? new Set([hitRate]) : new Set()}
      onChange={(next) => {
        const value = [...next][0];
        onHitRateChange?.(
          value === "l5" || value === "l10" || value === "l15" ? value : null,
        );
      }}
    />
  );

  const extraFilters = (
    <>
      {bookmakerControl}
      {bookCountControl}
      {propositionControl}
      {sideControl}
      {hitRateControl}
    </>
  );

  const clearControl = hasActive ? (
    <button
      type="button"
      onClick={onClear}
      className={
        onBanner
          ? "rounded-full bg-c2 px-3 py-1.5 text-[14px] font-semibold text-c3 hover:bg-c2"
          : onPill
            ? "rounded-full border border-line bg-c2 px-3 py-1.5 text-[14px] font-semibold text-c3 hover:bg-c2 hover:text-c4"
            : "px-1.5 text-[14px] text-c3 transition-colors hover:text-c4"
      }
    >
      Clear filters
    </button>
  ) : null;

  const searchControl = (
    <input
      type="search"
      value={query}
      onChange={(event) => onQueryChange(event.target.value)}
      placeholder="Search player"
      aria-label="Search player"
      className={
        onBanner
          ? "w-40 rounded-full bg-c2 px-3 py-1.5 text-[14px] font-semibold text-c3 placeholder:font-medium placeholder:text-muted"
          : onPill
            ? "w-40 rounded-full border border-line bg-c2 px-3 py-1.5 text-[14px] font-semibold text-c3 placeholder:font-medium placeholder:text-muted"
            : "w-40 rounded border border-line bg-transparent px-2.5 py-1.5 text-[16px] text-c3 placeholder:text-muted"
      }
    />
  );

  if (split) {
    return (
      <div
        className="flex w-full items-center justify-between gap-3"
        aria-label="NBA prop picks filters"
      >
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          {gameControl}
          {extraFilters}
          {clearControl}
        </div>
        <div className="shrink-0">{searchControl}</div>
      </div>
    );
  }

  return (
    <div
      className="flex flex-wrap items-center gap-2"
      aria-label="NBA prop picks filters"
    >
      {gameControl}
      {extraFilters}
      {searchControl}
      {clearControl}
    </div>
  );
}
