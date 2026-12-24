import { useState } from "react";
import { GameSection } from "@/shared/ui/GameSection";
import type { ApiNbaOddsLinesBook } from "@/shared/lib/api";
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
import { NFL_BOARD } from "./nflGameLayout";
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

function SpreadBar({
  away,
  home,
  tick,
  dot,
  ariaLabel,
}: {
  away: string;
  home: string;
  tick: number;
  dot: number | null;
  ariaLabel: string;
}) {
  const toPct = (value: number) => ((value + 20) / 40) * 100;
  const center = 50;
  const tickPct = toPct(Math.min(Math.max(tick, -20), 20));
  const dotPct = dot == null ? null : toPct(dot);
  const fillLeft = dotPct == null ? center : Math.min(center, dotPct);
  const fillWidth = dotPct == null ? 0 : Math.abs(dotPct - center);

  return (
    <div className="mt-2">
      <div
        role="img"
        aria-label={ariaLabel}
        className="relative h-2 rounded-full bg-c1"
      >
        {dotPct != null ? (
          <span
            className="absolute top-0 h-2 bg-c4"
            style={{ left: `${fillLeft}%`, width: `${fillWidth}%` }}
          />
        ) : null}
        <span
          className="absolute top-[-3px] h-3.5 w-px bg-c3"
          style={{ left: `${tickPct}%` }}
        />
        {dotPct != null ? (
          <span
            className="absolute top-[-3px] size-3.5 -translate-x-1/2 rounded-full bg-c3"
            style={{ left: `${dotPct}%` }}
          />
        ) : null}
      </div>
      <div className="mt-1 flex justify-between text-[12px] text-muted">
        <span>{away} +20</span>
        <span>{home} +20</span>
      </div>
    </div>
  );
}

function TotalBar({
  scored,
  pace,
  line,
  scale,
  ariaLabel,
}: {
  scored: number | null;
  pace: number | null;
  line: number;
  scale: number;
  ariaLabel: string;
}) {
  const scoredPct = scored == null ? 0 : Math.min((scored / scale) * 100, 100);
  const pacePct =
    pace == null ? scoredPct : Math.min((pace / scale) * 100, 100);
  const tickPct = Math.min((line / scale) * 100, 100);

  return (
    <div
      role="img"
      aria-label={ariaLabel}
      className="relative mt-2 h-2 rounded-full bg-c1"
    >
      {pace != null && pace > (scored ?? 0) ? (
        <span
          className="absolute top-0 h-2 rounded-full opacity-70"
          style={{
            width: `${pacePct}%`,
            backgroundImage:
              "repeating-linear-gradient(90deg, var(--c4) 0 4px, transparent 4px 8px)",
          }}
        />
      ) : null}
      <span
        className="absolute top-0 h-2 rounded-full bg-c4"
        style={{ width: `${scoredPct}%` }}
      />
      <span
        className="absolute top-[-3px] h-3.5 w-px bg-c3"
        style={{ left: `${tickPct}%` }}
      />
    </div>
  );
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
  const bookLabel = picked ? formatSportsbook(picked.sportsbook) : null;
  const compareCount = books.filter((book) => book.latest).length;
  const scoresKnown = detail.away.score != null && detail.home.score != null;

  return (
    <GameSection data-testid="nfl-line-tracker" className={NFL_BOARD}>
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="font-semibold text-c3">
          {bookLabel ? `Closing lines · ${bookLabel}` : "Closing lines"}
        </h2>
      </div>
      {linesQuery.isPending ? (
        <p className="text-[18px] text-c3">Loading odds…</p>
      ) : !model ? (
        <p className="text-[18px] text-c3">Closing lines unavailable</p>
      ) : (
        <div className="space-y-4">
          {model.spread ? (
            <div>
              <div className="flex items-baseline justify-between gap-3">
                <p className="text-sm font-semibold text-c3">{model.spread.left}</p>
                {model.spread.right ? (
                  <p className="text-sm text-c4">{model.spread.right}</p>
                ) : null}
              </div>
              {scoresKnown ? (
                <SpreadBar
                  away={detail.away.abbrev}
                  home={detail.home.abbrev}
                  tick={model.spread.tick}
                  dot={model.spread.dot}
                  ariaLabel={model.spread.ariaLabel}
                />
              ) : null}
            </div>
          ) : null}
          {model.total ? (
            <div>
              <div className="flex items-baseline justify-between gap-3">
                <p className="text-sm font-semibold text-c3">{model.total.left}</p>
                {model.total.right ? (
                  <p className="text-sm text-c4">{model.total.right}</p>
                ) : null}
              </div>
              {scoresKnown ? (
                <>
                  <TotalBar
                    scored={model.total.scored}
                    pace={model.total.pace}
                    line={model.total.line}
                    scale={model.total.scale}
                    ariaLabel={model.total.ariaLabel}
                  />
                  <div className="mt-1 flex justify-between text-[12px] text-muted">
                    <span>{model.total.scoredLabel}</span>
                    {model.total.moreToGo ? <span>{model.total.moreToGo}</span> : null}
                  </div>
                </>
              ) : null}
            </div>
          ) : null}
          {model.money ? (
            <div>
              <div className="flex items-baseline justify-between gap-3">
                <p className="text-sm font-semibold text-c3">{model.money.left}</p>
                {model.money.right ? (
                  <p className="text-sm text-c4">{model.money.right}</p>
                ) : null}
              </div>
              {model.money.underdog ? (
                <p className="mt-1 text-[12px] text-muted">{model.money.underdog}</p>
              ) : null}
            </div>
          ) : null}
          {compareCount > 1 ? (
            <button
              type="button"
              aria-expanded={compareOpen}
              className="text-sm font-medium text-c3"
              onClick={() => setCompareOpen((open) => !open)}
            >
              Compare {compareCount} books
            </button>
          ) : null}
          {compareOpen ? (
            <NbaOddsBookTable
              detail={detail}
              bookTestIdPrefix="nfl-odds-book"
              rowsForMarket={(market) => rowsFromClosingBooks(books, market)}
            />
          ) : null}
        </div>
      )}
    </GameSection>
  );
}
