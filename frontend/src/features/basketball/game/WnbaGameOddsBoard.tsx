import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import { IconChevron } from "@/shared/ui/Icons";
import { OddsBookmakerLabel } from "@/shared/ui/OddsBookmakerLabel";
import {
  formatAmericanOdds,
  type WnbaOddsBoardTile,
  type WnbaOddsBookBoardView,
} from "../lib/wnbaOddsBoard";
import type { GameDetail, GameDetailTeam } from "../lib/types";
import { NBA_BOARD } from "./nbaGameLayout";

type Props = {
  detail: Pick<GameDetail, "away" | "home">;
  boards: WnbaOddsBookBoardView[];
  isPending?: boolean;
};

function formatAsOf(asOf: string | null): string | null {
  if (!asOf) return null;

  const timestamp = new Date(asOf);
  if (Number.isNaN(timestamp.getTime())) return asOf;

  return timestamp.toLocaleTimeString("en-US", {
    timeZone: "America/Los_Angeles",
    hour: "numeric",
    minute: "2-digit",
  });
}

/** Known sportsbook slugs keep their house casing; anything else is title-cased. */
const SPORTSBOOK_LABELS: Record<string, string> = {
  draftkings: "DraftKings",
  fanduel: "FanDuel",
  novig: "Novig",
  pinnacle: "Pinnacle",
  prizepicks: "PrizePicks",
  prophetx: "ProphetX",
  kalshi: "Kalshi",
  polymarket: "Polymarket",
  bovada: "Bovada",
  hardrock: "Hard Rock Bet",
  fanatics: "Fanatics",
  betmgm: "BetMGM",
  betrivers: "BetRivers",
  thescore: "theScore Bet",
  fliff: "Fliff",
};

const VISIBLE_ODDS_BOOKS = 3;

function formatSportsbook(sportsbook: string | null | undefined): string | null {
  const raw = sportsbook?.trim();
  if (!raw) return null;
  return SPORTSBOOK_LABELS[raw.toLowerCase()] ?? raw[0].toUpperCase() + raw.slice(1);
}

function formatTileLine(tile: WnbaOddsBoardTile): string | null {
  if (tile.kind === "money" || tile.line == null) return null;
  if (tile.kind === "total") return `${tile.side === "over" ? "o" : "u"}${tile.line}`;
  return tile.line > 0 ? `+${tile.line}` : String(tile.line);
}

function OddsTile({ tile }: { tile: WnbaOddsBoardTile }) {
  const line = formatTileLine(tile);
  const price = tile.price == null ? null : formatAmericanOdds(tile.price);

  if (tile.kind === "money") {
    return (
      <div className="flex min-h-[3.25rem] min-w-0 items-center justify-center rounded-[16px] border border-line bg-c2 px-2 py-1.5 text-center">
        <p className="truncate text-sm font-semibold leading-tight text-c3">
          {price ?? "–"}
        </p>
      </div>
    );
  }

  return (
    <div className="flex min-h-[3.25rem] min-w-0 flex-col items-center justify-center rounded-[16px] border border-line bg-c2 px-2 py-1.5 text-center">
      <p className="truncate text-sm font-semibold leading-tight text-c3">
        {line ?? "–"}
      </p>
      <p className="mt-0.5 truncate text-[12px] font-medium leading-tight text-c3">
        {price ?? "–"}
      </p>
    </div>
  );
}

const COLUMN_LABELS = ["Money", "Total", "Spread"] as const;

/** Fixed team column so Money / Total / Spread tiles align across rows. */
const ODDS_ROW_GRID =
  "grid grid-cols-[4.5rem_minmax(0,1fr)] items-center gap-3";

function OddsColumnHeaders() {
  return (
    <div className={ODDS_ROW_GRID} aria-hidden="true">
      <div />
      <div className="grid grid-cols-3 gap-1.5">
        {COLUMN_LABELS.map((label) => (
          <p
            key={label}
            className="text-center text-[12px] font-medium uppercase tracking-wide text-c3"
          >
            {label}
          </p>
        ))}
      </div>
    </div>
  );
}

function TeamOddsRow({
  team,
  row,
}: {
  team: GameDetailTeam;
  row: WnbaOddsBookBoardView["rows"][number];
}) {
  return (
    <div className={ODDS_ROW_GRID}>
      <div className="flex min-w-0 items-center gap-1.5">
        {team.logoUrl ? (
          <img src={team.logoUrl} alt="" className="size-5 shrink-0 object-contain" />
        ) : null}
        <span className="truncate text-sm font-semibold text-c3">
          {team.abbrev}
        </span>
      </div>
      <div className="grid grid-cols-3 items-stretch gap-1.5">
        <OddsTile tile={row.money} />
        <OddsTile tile={row.total} />
        <OddsTile tile={row.spread} />
      </div>
    </div>
  );
}

function BookOddsBlock({
  detail,
  board,
}: {
  detail: Pick<GameDetail, "away" | "home">;
  board: WnbaOddsBookBoardView;
}) {
  const awayRow = board.rows.find((row) => row.side === "away");
  const homeRow = board.rows.find((row) => row.side === "home");
  const bookmaker = formatSportsbook(board.sportsbook);

  if (!awayRow || !homeRow) return null;

  return (
    <div className="space-y-2">
      {bookmaker ? (
        <OddsBookmakerLabel
          sportsbook={board.sportsbook}
          label={bookmaker}
          testId={`wnba-odds-book-${board.sportsbook}`}
        />
      ) : null}
      <TeamOddsRow team={detail.away} row={awayRow} />
      <TeamOddsRow team={detail.home} row={homeRow} />
    </div>
  );
}

export function WnbaGameOddsBoard({ detail, boards, isPending }: Props) {
  const [showAllBooks, setShowAllBooks] = useState(false);
  const asOf = formatAsOf(boards[0]?.asOf ?? null);
  const completeBoards = boards.filter((board) => {
    const awayRow = board.rows.find((row) => row.side === "away");
    const homeRow = board.rows.find((row) => row.side === "home");
    return Boolean(awayRow && homeRow);
  });
  const visibleBoards = showAllBooks
    ? completeBoards
    : completeBoards.slice(0, VISIBLE_ODDS_BOOKS);
  const hasMoreBooks = completeBoards.length > VISIBLE_ODDS_BOOKS;

  return (
    <GameSection data-testid="wnba-game-odds-board" className={NBA_BOARD}>
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="font-semibold text-c3">Odds</h2>
        {asOf ? (
          <p className="text-right text-xs text-muted">Odds as of {asOf}</p>
        ) : null}
      </div>
      {isPending ? (
        <p className="text-[18px] text-c3">Loading odds…</p>
      ) : completeBoards.length === 0 ? (
        <p className="text-[18px] text-c3">Odds unavailable</p>
      ) : (
        <div className="space-y-4">
          <OddsColumnHeaders />
          {visibleBoards.map((board) => (
            <BookOddsBlock
              key={board.sportsbook}
              detail={detail}
              board={board}
            />
          ))}
          {hasMoreBooks ? (
            <button
              type="button"
              aria-expanded={showAllBooks}
              className="flex w-full items-center justify-center gap-1 text-sm font-medium text-c3"
              onClick={() => setShowAllBooks((open) => !open)}
            >
              {showAllBooks ? "Show fewer odds" : "Show more odds"}
              <IconChevron
                className={`size-4 transition-transform ${showAllBooks ? "rotate-180" : ""}`}
              />
            </button>
          ) : null}
        </div>
      )}
    </GameSection>
  );
}
