import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { IconChevron } from "@/shared/ui/Icons";
import type { ApiPropBoardRow } from "@/shared/lib/api";
import betMgmIcon from "@/assets/betmgm-icon.svg?raw";
import caesarsIcon from "@/assets/caesars-icon.svg?raw";
import draftKingsIcon from "@/assets/draftkings-odds-icon.svg?raw";
import fanDuelIcon from "@/assets/fanduel-odds-icon.svg?raw";
import fliffIcon from "@/assets/fliff-icon.svg?raw";
import kalshiIcon from "@/assets/kalshi-odds-icon.svg?raw";
import novigIcon from "@/assets/novig-odds-icon.svg?raw";
import polymarketIcon from "@/assets/polymarket-odds-icon.svg?raw";
import pinnacleIcon from "@/assets/pinnacle-icon.svg?raw";
import prizePicksIcon from "@/assets/prizepicks-odds-icon.svg?raw";
import prophetXIcon from "@/assets/prophetx-odds-icon.svg?raw";
import underdogIcon from "@/assets/underdog-odds-icon.svg?raw";
import { bookDisplayName } from "@/features/basketball/lib/wnbaBookLabels";
import { formatAmericanOdds } from "@/features/basketball/lib/wnbaOddsBoard";
import { nbaTeamLogoUrl } from "./nbaTeamLogos";
import { PlayerNameButton } from "@/features/basketball/game/stats/openPlayer";
import { FormBars } from "@/features/basketball/game/stats/FormBars";
import { HitCountCell } from "@/features/basketball/game/stats/HitCountCell";
import {
  orderedNbaBoardBooks,
  sortNbaPropBoardRows,
  type NbaPropBoardSort,
  type NbaPropBoardSortKey,
} from "./sortNbaPropBoard";
const VISIBLE_ODDS_CHIPS = 3;
export const NBA_PROP_BOARD_PAGE_SIZE = 30;
const PRIZEPICKS_AMERICAN = -137;

// Inline SVGs so `currentColor` paints on the dark table.
// `fliff` is the board key for fliff-icon.svg.
const BOOK_SVGS: Record<string, string> = {
  betmgm: betMgmIcon,
  caesars: caesarsIcon,
  draftkings: draftKingsIcon,
  fanduel: fanDuelIcon,
  fliff: fliffIcon,
  kalshi: kalshiIcon,
  novig: novigIcon,
  polymarket: polymarketIcon,
  pinnacle: pinnacleIcon,
  prizepicks: prizePicksIcon,
  prophetx: prophetXIcon,
  underdog: underdogIcon,
};

const BOOK_SHORT: Record<string, string> = {
  prophetx: "PX",
  novig: "NV",
  draftkings: "DK",
  fanduel: "FD",
  betmgm: "MGM",
  caesars: "CZR",
  bet365: "365",
  kalshi: "KAL",
  polymarket: "POL",
  bovada: "BOV",
  fliff: "FLF",
  prizepicks: "PP",
  underdog: "UD",
};

type NbaPropPicksTableProps = {
  rows: ApiPropBoardRow[];
  isLoading?: boolean;
  isError?: boolean;
  /** When set, sort that hit-rate column highest → lowest. */
  hitRateWindow?: "l5" | "l10" | "l15" | null;
  teamLogoUrl?: (abbrev: string) => string | null;
};

const COLUMNS: {
  key: NbaPropBoardSortKey;
  label: string;
  sortable: boolean;
}[] = [
  { key: "player", label: "Proposition", sortable: true },
  { key: "line", label: "Line", sortable: true },
  { key: "odds", label: "Odds", sortable: true },
  { key: "ip", label: "IP", sortable: true },
  { key: "l5", label: "L5", sortable: true },
  { key: "l10", label: "L10", sortable: true },
  { key: "l15", label: "L15", sortable: true },
  { key: "h2h", label: "H2H", sortable: true },
];

const HIT_SORT_KEYS = new Set<NbaPropBoardSortKey>(["l5", "l10", "l15", "h2h"]);

function formBarLine(row: ApiPropBoardRow): number | null {
  if (row.side === "win") return 0.5;
  // Cover hits when margin + handicap > 0, which is the same as margin > -handicap.
  if (row.side === "cover") return row.line == null ? null : -row.line;
  return row.line;
}

function formBarSide(row: ApiPropBoardRow): "over" | "under" {
  return row.side === "under" ? "under" : "over";
}

const ROW_BOX_BG =
  "bg-c2 transition-colors group-hover:bg-c2";
const ROW_BOX_BORDER = "border-line group-hover:border-line";
const ROW_BOX_FIRST = `rounded-l-lg border-y border-l ${ROW_BOX_BG} ${ROW_BOX_BORDER}`;
const ROW_BOX_MIDDLE = `border-y ${ROW_BOX_BG} ${ROW_BOX_BORDER}`;
const ROW_BOX_LAST = "rounded-r-lg border-r";

function hitBoxClass(pct: number | null): string {
  if (pct == null) return `${ROW_BOX_BG} text-c3`;
  if (pct >= 67) return "bg-emerald-500/15 text-emerald-300";
  if (pct >= 45) return "bg-amber-500/15 text-amber-300";
  return "bg-rose-500/15 text-rose-300";
}

function BookMark({ book, label }: { book: string; label: string }) {
  const svg = BOOK_SVGS[book];
  if (svg) {
    return (
      <span
        className="inline-flex size-3.5 shrink-0 text-c3 [&_svg]:block [&_svg]:size-3.5"
        dangerouslySetInnerHTML={{ __html: svg }}
      />
    );
  }
  const short = BOOK_SHORT[book] ?? label.slice(0, 3).toUpperCase();
  const boldMark = book === "bet365";
  return (
    <span
      className={`text-[12px] tracking-wide text-c3 ${
        boldMark ? "font-bold" : "font-semibold"
      }`}
    >
      {short}
    </span>
  );
}

function BookChip({
  book,
  american,
  url,
}: {
  book: string;
  american: number | null;
  url: string | null;
}) {
  const label = bookDisplayName(book);
  const displayAmerican = postedAmerican(book, american);
  if (displayAmerican == null) return null;
  const oddsText = formatAmericanOdds(displayAmerican);
  const aria = `${label} ${oddsText}`;
  const inner = (
    <>
      <BookMark book={book} label={label} />
      <span className="text-[12px] text-c3">{oddsText}</span>
    </>
  );
  const className = "inline-flex items-center gap-1";
  if (url) {
    return (
      <a
        href={url}
        target="_blank"
        rel="noreferrer"
        className={`${className} hover:opacity-80`}
        aria-label={aria}
      >
        {inner}
      </a>
    );
  }
  return (
    <span className={className} aria-label={aria}>
      {inner}
    </span>
  );
}

function postedAmerican(
  book: string,
  american: number | null,
): number | null {
  if (book === "prizepicks") return PRIZEPICKS_AMERICAN;
  return american;
}

function OddsOverflow({ chips }: { chips: ApiPropBoardRow["books"] }) {
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLSpanElement>(null);
  const [pos, setPos] = useState({ top: 0, left: 0 });

  function show() {
    const rect = triggerRef.current?.getBoundingClientRect();
    if (rect) {
      setPos({ top: rect.bottom + 4, left: rect.left });
    }
    setOpen(true);
  }

  if (chips.length === 0) return null;

  return (
    <>
      <span
        ref={triggerRef}
        className="inline-flex items-center gap-0.5 text-[12px] font-medium text-c3"
        onMouseEnter={show}
        onMouseLeave={() => setOpen(false)}
      >
        <span>+{chips.length}</span>
        <button
          type="button"
          data-testid="odds-overflow-arrow"
          aria-label={`${chips.length} more books`}
          className="inline-flex bg-transparent p-0 text-c3 hover:text-c4"
          onFocus={show}
          onBlur={() => setOpen(false)}
        >
          <IconChevron
            className={`size-3 transition-transform ${open ? "rotate-180" : ""}`}
          />
        </button>
      </span>
      {open
        ? // Portal so the table's overflow-x-auto wrapper cannot clip the tooltip.
          createPortal(
            <div
              role="tooltip"
              data-testid="odds-overflow-panel"
              className="pointer-events-none fixed z-50 flex min-w-[6rem] flex-col gap-1.5 rounded border border-line bg-c2 px-2.5 py-2 shadow-lg"
              style={{ top: pos.top, left: pos.left }}
            >
              {chips.map((chip) => (
                <BookChip
                  key={chip.book}
                  book={chip.book}
                  american={chip.american}
                  url={chip.url}
                />
              ))}
            </div>,
            document.body,
          )
        : null}
    </>
  );
}

function OddsCell({ row }: { row: ApiPropBoardRow }) {
  const books = orderedNbaBoardBooks(row.books).filter(
    (chip) =>
      postedAmerican(chip.book, chip.american) != null &&
      (chip.line == null || chip.line === row.line),
  );
  if (books.length === 0) {
    return (
      <div data-testid="odds-cell" className="font-mono text-sm text-c3">
        —
      </div>
    );
  }
  const visible = books.slice(0, VISIBLE_ODDS_CHIPS);
  const overflow = books.slice(VISIBLE_ODDS_CHIPS);
  return (
    <div data-testid="odds-cell" className="flex flex-wrap items-center gap-3">
      {visible.map((chip) => (
        <BookChip
          key={chip.book}
          book={chip.book}
          american={chip.american}
          url={chip.url}
        />
      ))}
      <OddsOverflow chips={overflow} />
    </div>
  );
}

function PlayerIcon({
  row,
  teamLogoUrl,
}: {
  row: ApiPropBoardRow;
  teamLogoUrl: (abbrev: string) => string | null;
}) {
  const [imgFailed, setImgFailed] = useState(false);
  const initial = (row.player_name.trim()[0] ?? "?").toUpperCase();
  const teamAbbrev = "team_abbrev" in row ? row.team_abbrev : null;
  const teamLogo = teamAbbrev ? teamLogoUrl(teamAbbrev) : null;
  const showImg = Boolean(row.headshot_url) && !imgFailed;
  return (
    <div
      data-testid="board-row-player-icon"
      className="flex shrink-0 items-end"
    >
      <div className="size-8 shrink-0">
        {showImg ? (
          <img
            src={row.headshot_url!}
            alt=""
            className="size-8 rounded-full bg-c2 object-cover"
            onError={() => setImgFailed(true)}
          />
        ) : (
          <span className="flex size-8 items-center justify-center rounded-full bg-c2 text-xs font-semibold text-c3">
            {initial}
          </span>
        )}
      </div>
      {teamLogo ? (
        <div className="-mb-2 -ml-2 size-4 shrink-0">
          <img
            src={teamLogo}
            alt={teamAbbrev ?? ""}
            title={teamAbbrev ?? undefined}
            data-testid="board-row-team-logo"
            className="size-4 rounded-full bg-c2 object-contain"
          />
        </div>
      ) : null}
    </div>
  );
}

function CompositeCell({
  row,
  teamLogoUrl,
}: {
  row: ApiPropBoardRow;
  teamLogoUrl: (abbrev: string) => string | null;
}) {
  return (
    <div className="flex min-w-[14rem] items-center gap-2.5">
      <PlayerIcon row={row} teamLogoUrl={teamLogoUrl} />
      <div className="min-w-0 grow truncate">
        <div
          data-testid="board-row-headline"
          className="flex min-w-0 items-center gap-1.5"
        >
          <PlayerNameButton
            testId="board-row-name"
            name={row.player_name}
            extra={{
              stat: row.stat,
              line: row.line,
              opponent: row.opponent_abbrev ?? undefined,
              side: "home_away" in row ? (row.home_away ?? undefined) : undefined,
            }}
          />
        </div>
        <p
          data-testid="board-row-market"
          className="truncate text-sm font-bold text-c3"
        >
          {row.market_label}
        </p>
      </div>
    </div>
  );
}

function HitCell({
  testId,
  value,
  isLast = false,
  count,
  games,
  line,
  side,
}: {
  testId: string;
  value: number | null;
  isLast?: boolean;
  count?: { hits: number; n: number } | null;
  games?: { value: number | null; low_min?: boolean }[];
  line?: number | null;
  side?: string;
}) {
  return (
    <td
      data-testid={testId}
      className={`border-y border-l px-2 py-2.5 text-center ${ROW_BOX_BORDER} ${
        isLast ? ROW_BOX_LAST : ""
      } ${hitBoxClass(value)}`}
    >
      <span className="text-[13px] font-semibold">
        {value == null ? "—" : `${value}%`}
      </span>
      {count ? (
        <div className="text-[12px]">
          <HitCountCell count={count} />
        </div>
      ) : null}
      {games && games.length > 0 && line != null ? (
        <FormBars
          games={games}
          line={line}
          side={side === "under" ? "under" : "over"}
        />
      ) : null}
    </td>
  );
}

export function NbaPropPicksTable({
  rows,
  isLoading = false,
  isError = false,
  hitRateWindow = null,
  teamLogoUrl = nbaTeamLogoUrl,
}: NbaPropPicksTableProps) {
  const [sort, setSort] = useState<NbaPropBoardSort | null>(null);
  const [page, setPage] = useState(0);
  const sorted = useMemo(() => sortNbaPropBoardRows(rows, sort), [rows, sort]);

  useEffect(() => {
    if (hitRateWindow) {
      setSort({ key: hitRateWindow, direction: "desc" });
    } else {
      setSort(null);
    }
    setPage(0);
  }, [hitRateWindow]);

  const listSignature = `${rows.length}:${rows[0]?.player_name ?? ""}:${rows[rows.length - 1]?.player_name ?? ""}:${rows[0]?.stat ?? ""}:${rows[rows.length - 1]?.stat ?? ""}`;
  useEffect(() => {
    setPage(0);
  }, [listSignature]);

  const totalPages = Math.max(
    1,
    Math.ceil(sorted.length / NBA_PROP_BOARD_PAGE_SIZE),
  );
  const safePage = Math.min(page, totalPages - 1);
  const start = safePage * NBA_PROP_BOARD_PAGE_SIZE;
  const pageRows = sorted.slice(start, start + NBA_PROP_BOARD_PAGE_SIZE);
  const end = start + pageRows.length;
  const showPager = sorted.length > NBA_PROP_BOARD_PAGE_SIZE;

  function onSort(key: NbaPropBoardSortKey) {
    setPage(0);
    setSort((current) => {
      if (!current || current.key !== key) {
        return { key, direction: "asc" };
      }
      return {
        key,
        direction: current.direction === "asc" ? "desc" : "asc",
      };
    });
  }

  return (
    <section className="space-y-3">
      {isLoading ? (
        <div
          aria-label="Loading NBA prop picks"
          className="h-64 animate-pulse rounded bg-c2"
        />
      ) : isError ? (
        <p className="px-1 text-[14px] text-c3">Prop lines unavailable</p>
      ) : sorted.length === 0 ? (
        <p className="px-1 text-[14px] text-c3">No board yet</p>
      ) : (
        <>
          <div className="overflow-x-auto">
          <table className="w-full min-w-[64rem] border-separate border-spacing-x-0 border-spacing-y-1.5 text-left">
            <thead className="sticky top-0">
              <tr className="border-b border-line text-[12px] font-semibold uppercase tracking-wide text-c3">
                {COLUMNS.map((column) => {
                  const isHit =
                    column.sortable &&
                    HIT_SORT_KEYS.has(column.key as NbaPropBoardSortKey);
                  if (!column.sortable) {
                    return (
                      <th
                        key={column.key}
                        className="px-2 py-2 font-semibold"
                      >
                        {column.label}
                      </th>
                    );
                  }
                  const active = sort?.key === column.key;
                  const ariaSort = !active
                    ? "none"
                    : sort.direction === "asc"
                      ? "ascending"
                      : "descending";
                  return (
                    <th
                      key={column.key}
                      className={`px-2 py-2 font-semibold ${
                        isHit ? "text-center" : ""
                      }`}
                      aria-sort={ariaSort}
                    >
                      <button
                        type="button"
                        onClick={() =>
                          onSort(column.key as NbaPropBoardSortKey)
                        }
                        className={`bg-transparent p-0 uppercase tracking-wide text-c3 hover:text-c4 ${
                          isHit ? "w-full text-center" : "text-left"
                        }`}
                      >
                        {column.label}
                      </button>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {pageRows.map((row) => (
                <tr
                  key={`${row.player_name}:${row.stat}:${row.side}:${row.line}:${"game_id" in row ? (row.game_id ?? "") : ""}`}
                  data-testid="board-row"
                  className="group"
                >
                  <td className={`px-2 py-2 ${ROW_BOX_FIRST}`}>
                    <CompositeCell row={row} teamLogoUrl={teamLogoUrl} />
                  </td>
                  <td
                    className={`px-2 py-2 font-mono text-sm text-c3 ${ROW_BOX_MIDDLE}`}
                    data-testid="line-cell"
                  >
                    {(() => {
                      const displayAmerican = postedAmerican(
                        row.anchor.book,
                        row.anchor.american,
                      );
                      const oddsText =
                        displayAmerican == null
                          ? "—"
                          : formatAmericanOdds(displayAmerican);
                      return (
                        <div className="flex flex-col gap-0.5">
                          <span>{row.line == null ? "ML" : row.line}</span>
                          <span className="inline-flex items-center gap-1">
                            <BookMark
                              book={row.anchor.book}
                              label={bookDisplayName(row.anchor.book)}
                            />
                            <span className="font-mono text-[12px] text-c3">
                              {oddsText}
                            </span>
                          </span>
                        </div>
                      );
                    })()}
                  </td>
                  <td className={`px-2 py-2 ${ROW_BOX_MIDDLE}`}>
                    <OddsCell row={row} />
                  </td>
                  <td
                    className={`px-2 py-2 text-sm text-c3 ${ROW_BOX_MIDDLE}`}
                    data-testid="ip-cell"
                  >
                    {row.ip_pct == null ? "—" : `${row.ip_pct}%`}
                  </td>
                  <HitCell testId="hit-l5-cell" value={row.hit_l5} />
                  <HitCell
                    testId="hit-l10-cell"
                    value={row.hit_l10}
                    count={row.hits_l10}
                    games={row.last10}
                    line={formBarLine(row)}
                    side={formBarSide(row)}
                  />
                  <HitCell testId="hit-l15-cell" value={row.hit_l15} />
                  <HitCell testId="hit-h2h-cell" value={row.hit_h2h} isLast />
                </tr>
              ))}
            </tbody>
          </table>
        </div>
          <div className="flex flex-wrap items-center justify-between gap-2 px-1">
            <p className="text-[14px] text-c3">
              Showing {start + 1}–{end} of {sorted.length}
            </p>
            {showPager ? (
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={safePage <= 0}
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  className="rounded border border-line px-2.5 py-0.5 text-[14px] text-c3 enabled:hover:text-c4 disabled:cursor-not-allowed disabled:opacity-35"
                >
                  Previous
                </button>
                <span className="text-[14px] text-c3">
                  Page {safePage + 1} of {totalPages}
                </span>
                <button
                  type="button"
                  disabled={safePage >= totalPages - 1}
                  onClick={() =>
                    setPage((p) => Math.min(totalPages - 1, p + 1))
                  }
                  className="rounded border border-line px-2.5 py-0.5 text-[14px] text-c3 enabled:hover:text-c4 disabled:cursor-not-allowed disabled:opacity-35"
                >
                  Next
                </button>
              </div>
            ) : null}
          </div>
        </>
      )}
    </section>
  );
}
