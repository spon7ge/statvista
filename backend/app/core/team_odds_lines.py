"""Map odds-API closing outcomes onto per-book team boards."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, Literal

from pydantic import ValidationError

from app.core.scraper_team_odds import SCRAPER_BOOKS
from app.domains.nba.schemas_closing import ClosingOutcome
from app.domains.nba.schemas_odds_lines import NbaOddsLinesBook, NbaOddsLinesResponse
from app.schemas.odds import (
    WnbaOddsBoard,
    WnbaOddsBoardLine,
    WnbaOddsBoardSide,
    WnbaOddsBoardTotal,
)

logger = logging.getLogger(__name__)

_MARKETS = {"moneyline", "spread", "total", "run_line", "total_runs"}
_PREFERRED_BOOKS = [book for book, _folder in SCRAPER_BOOKS if book != "prizepicks"]
_PREFERRED_BOOKS += ["hardrock", "fanatics", "betmgm", "betrivers", "thescore", "fliff"]

CanonicalTeam = Callable[[str | None], str | None]


def _board_from_rows(
    rows: list[ClosingOutcome],
    *,
    which: Literal["open", "closing"],
) -> tuple[WnbaOddsBoard | None, str | None]:
    money: dict[str, int | None] = {}
    spread: dict[str, tuple[float, int | None]] = {}
    total: dict[str, tuple[float, int | None]] = {}
    latest_at: str | None = None

    for row in rows:
        price = row.open if which == "open" else row.closing
        if price is None:
            continue
        scraped = price.scraped_at
        if scraped and (latest_at is None or scraped > latest_at):
            latest_at = scraped
        if row.market_raw == "moneyline" and row.side in {"away", "home"}:
            money[row.side] = price.price_american
        elif row.market_raw in {"spread", "run_line"} and row.side in {"away", "home"} and price.line is not None:
            spread[row.side] = (price.line, price.price_american)
        elif row.market_raw in {"total", "total_runs"} and row.side in {"over", "under"} and price.line is not None:
            total[row.side] = (price.line, price.price_american)

    away_spread = spread.get("away")
    home_spread = spread.get("home")
    if away_spread and home_spread and away_spread[0] + home_spread[0] != 0:
        away_spread = None
        home_spread = None
    elif not (away_spread and home_spread):
        away_spread = None
        home_spread = None

    over = total.get("over")
    under = total.get("under")
    if over and under and over[0] != under[0]:
        over = None
        under = None
    elif not (over and under):
        over = None
        under = None

    if not money and not away_spread and not over:
        return None, latest_at

    board = WnbaOddsBoard(
        away=WnbaOddsBoardSide(
            moneyline=money.get("away"),
            spread=(
                WnbaOddsBoardLine(line=away_spread[0], price=away_spread[1])
                if away_spread
                else None
            ),
            total=(
                WnbaOddsBoardTotal(side="over", line=over[0], price=over[1])
                if over
                else None
            ),
        ),
        home=WnbaOddsBoardSide(
            moneyline=money.get("home"),
            spread=(
                WnbaOddsBoardLine(line=home_spread[0], price=home_spread[1])
                if home_spread
                else None
            ),
            total=(
                WnbaOddsBoardTotal(side="under", line=under[0], price=under[1])
                if under
                else None
            ),
        ),
    )
    return board, latest_at


def _book_sort_key(book: str) -> tuple[int, str]:
    try:
        return (_PREFERRED_BOOKS.index(book), book)
    except ValueError:
        return (len(_PREFERRED_BOOKS), book)


def build_team_odds_lines(
    raw_rows: list[dict[str, Any]],
    *,
    away: str,
    home: str,
    canonical: CanonicalTeam,
) -> NbaOddsLinesResponse:
    want_away = canonical(away)
    want_home = canonical(home)
    if not want_away or not want_home:
        return NbaOddsLinesResponse(books=[])

    by_book: dict[str, list[ClosingOutcome]] = {}
    for raw in raw_rows:
        try:
            row = ClosingOutcome.model_validate(raw)
        except ValidationError:
            logger.warning("skipping an unreadable closing outcome")
            continue
        if row.market_raw not in _MARKETS:
            continue
        row_away = canonical(row.away_team)
        row_home = canonical(row.home_team)
        if row_away != want_away or row_home != want_home:
            continue
        by_book.setdefault(row.book, []).append(row)

    books: list[NbaOddsLinesBook] = []
    for sportsbook in sorted(by_book, key=_book_sort_key):
        rows = by_book[sportsbook]
        opened, _open_at = _board_from_rows(rows, which="open")
        latest, latest_at = _board_from_rows(rows, which="closing")
        if opened is None and latest is None:
            continue
        books.append(
            NbaOddsLinesBook(
                sportsbook=sportsbook,
                open=opened,
                latest=latest,
                latest_at=latest_at if latest is not None else None,
            )
        )
    return NbaOddsLinesResponse(books=books)
