"""Closing spread and total for one NBA game."""

from __future__ import annotations

from typing import Any

from app.core.odds_api import get_closing_quotes
from app.domains.nba.odds_lines import build_nba_odds_lines

_BOOKS = ("draftkings", "fanduel", "pinnacle")


def _with_quote_key(price: Any) -> Any:
    # ClosingPrice requires quote_key; some closing rows omit it.
    if not isinstance(price, dict) or price.get("quote_key"):
        return price
    filled = dict(price)
    filled["quote_key"] = "close"
    return filled


def _readable_rows(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in raw:
        row = dict(item)
        if "open" in row:
            row["open"] = _with_quote_key(row.get("open"))
        if "closing" in row:
            row["closing"] = _with_quote_key(row.get("closing"))
        rows.append(row)
    return rows


def closing_market(date: str, away: str, home: str) -> dict[str, float | None]:
    raw = get_closing_quotes("nba", date, kind="game")
    lines = build_nba_odds_lines(_readable_rows(raw), away=away, home=home)
    by_book = {book.sportsbook.strip().lower(): book for book in lines.books}
    preferred = [*_BOOKS, *by_book.keys()]
    partial = {"margin": None, "total": None}
    for name in preferred:
        book = by_book.get(name)
        latest = None if book is None else book.latest
        if latest is None:
            continue
        home_spread = None if latest.home.spread is None else latest.home.spread.line
        # Game total lives on each side of the board, not on the board itself.
        total_board = latest.away.total if latest.away.total is not None else latest.home.total
        total = None if total_board is None else total_board.line
        packed = {
            "margin": None if home_spread is None else -float(home_spread),
            "total": None if total is None else float(total),
        }
        # Keep a line already taken from an earlier preferred book.
        if partial["margin"] is None and packed["margin"] is not None:
            partial["margin"] = packed["margin"]
        if partial["total"] is None and packed["total"] is not None:
            partial["total"] = packed["total"]
        if partial["margin"] is not None and partial["total"] is not None:
            return partial
    return partial
