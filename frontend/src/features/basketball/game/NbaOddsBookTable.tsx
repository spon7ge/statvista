import { useEffect, useId, useState, type KeyboardEvent } from "react";
import { OddsBookmakerLabel } from "@/shared/ui/OddsBookmakerLabel";
import { formatAmericanOdds } from "../lib/wnbaOddsBoard";
type OddsTableTeam = {
  abbrev: string;
  logoUrl: string | null;
};
import {
  bestBooksForSide,
  captionForCell,
  firstMarketWithData,
  formatSportsbook,
  rowHasMarket,
  type OddsMarket,
  type OddsTableRow,
} from "./nbaOddsTableRows";

const MARKETS: { id: OddsMarket; label: string }[] = [
  { id: "spread", label: "Spread" },
  { id: "total", label: "Total" },
  { id: "money", label: "Money" },
];

function formatCellLine(line: number | null, market: OddsMarket): string | null {
  if (line == null || market === "money") return null;
  if (market === "spread") return line > 0 ? `+${line}` : String(line);
  return String(line);
}

function OddsCell({
  cell,
  market,
  best,
}: {
  cell: OddsTableRow["away"];
  market: OddsMarket;
  best: boolean;
}) {
  const line = formatCellLine(cell.line, market);
  const price = cell.price == null ? null : formatAmericanOdds(cell.price);
  const caption = captionForCell(cell, market);
  const empty = market === "money" ? price == null : line == null && price == null;

  return (
    <div
      className={`flex min-h-[42px] min-w-0 flex-col items-center justify-center px-1 py-1 text-center ${
        best
          ? "rounded-[16px] border border-line bg-c4 text-c1"
          : "text-c3"
      }`}
    >
      {best ? <span className="sr-only">Best number</span> : null}
      {empty ? (
        <p className="text-sm">–</p>
      ) : market === "money" ? (
        <p className="text-sm font-semibold leading-tight">{price ?? "–"}</p>
      ) : (
        <>
          <p className="text-sm font-semibold leading-tight">{line ?? "–"}</p>
          <p className="text-sm font-normal leading-tight">{price ?? "–"}</p>
        </>
      )}
      {caption ? (
        <p
          className={`text-[12px] leading-tight ${best ? "text-c1" : "text-muted"}`}
        >
          {caption}
        </p>
      ) : null}
    </div>
  );
}

export function NbaOddsBookTable({
  detail,
  rowsForMarket,
  bookTestIdPrefix = "nba-odds-book",
}: {
  detail: { away: OddsTableTeam; home: OddsTableTeam };
  rowsForMarket: (market: OddsMarket) => OddsTableRow[];
  bookTestIdPrefix?: string;
}) {
  const tablistId = useId();
  const spreadRows = rowsForMarket("spread");
  const totalRows = rowsForMarket("total");
  const moneyRows = rowsForMarket("money");
  const defaultMarket = firstMarketWithData(
    spreadRows.length > 0,
    totalRows.length > 0,
    moneyRows.length > 0,
  );
  const [market, setMarket] = useState<OddsMarket>(defaultMarket);

  useEffect(() => {
    const rows = rowsForMarket(market);
    if (rows.length === 0) setMarket(defaultMarket);
  }, [defaultMarket, market, rowsForMarket]);

  const rows = rowsForMarket(market);
  const bestAway = bestBooksForSide(rows, market, "away");
  const bestHome = bestBooksForSide(rows, market, "home");

  function moveMarket(nextIndex: number) {
    const next = MARKETS[(nextIndex + MARKETS.length) % MARKETS.length];
    setMarket(next.id);
    document.getElementById(`${tablistId}-${next.id}`)?.focus();
  }

  function onTabKey(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    if (event.key === "ArrowRight" || event.key === "ArrowDown") {
      event.preventDefault();
      moveMarket(index + 1);
    } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
      event.preventDefault();
      moveMarket(index - 1);
    } else if (event.key === "Home") {
      event.preventDefault();
      moveMarket(0);
    } else if (event.key === "End") {
      event.preventDefault();
      moveMarket(MARKETS.length - 1);
    }
  }

  return (
    <div>
      <div
        role="tablist"
        aria-label="Odds market"
        className="mb-3 grid h-[37px] grid-cols-3 overflow-clip rounded-[16px] border border-line"
      >
        {MARKETS.map((entry, index) => (
          <button
            key={entry.id}
            id={`${tablistId}-${entry.id}`}
            type="button"
            role="tab"
            aria-selected={market === entry.id}
            tabIndex={market === entry.id ? 0 : -1}
            className={`text-sm font-medium ${
              market === entry.id ? "bg-c4 text-c1" : "bg-c2 text-c3"
            }`}
            onClick={() => setMarket(entry.id)}
            onKeyDown={(event) => onTabKey(event, index)}
          >
            {entry.label}
          </button>
        ))}
      </div>
      <div className="grid grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_minmax(0,1fr)] items-end gap-2 pb-1">
        <div />
        {market === "total" ? (
          <>
            <p className="text-center text-[12px] font-medium text-c3">Over</p>
            <p className="text-center text-[12px] font-medium text-c3">Under</p>
          </>
        ) : (
          <>
            <TeamHead team={detail.away} />
            <TeamHead team={detail.home} />
          </>
        )}
      </div>
      <div>
        {rows.map((row) => {
          const label = formatSportsbook(row.sportsbook);
          return (
            <div
              key={row.sportsbook}
              className="grid min-h-[42px] grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_minmax(0,1fr)] items-center gap-2 border-t border-line"
            >
              {label ? (
                <OddsBookmakerLabel
                  sportsbook={row.sportsbook}
                  label={label}
                  testId={`${bookTestIdPrefix}-${row.sportsbook}`}
                />
              ) : (
                <span />
              )}
              <OddsCell
                cell={row.away}
                market={market}
                best={bestAway.has(row.sportsbook)}
              />
              <OddsCell
                cell={row.home}
                market={market}
                best={bestHome.has(row.sportsbook)}
              />
            </div>
          );
        })}
      </div>
      {rows.some((row) => rowHasMarket(row, market)) ? (
        <p className="mt-2 text-[12px] text-muted">
          “From” is the first number we saved.
        </p>
      ) : null}
    </div>
  );
}

function TeamHead({
  team,
}: {
  team: OddsTableTeam;
}) {
  return (
    <div className="flex min-w-0 items-center justify-center gap-1">
      {team.logoUrl ? (
        <img
          src={team.logoUrl}
          alt=""
          className="size-5 shrink-0 object-contain"
        />
      ) : null}
      <span className="truncate text-sm font-semibold text-c3">{team.abbrev}</span>
    </div>
  );
}
