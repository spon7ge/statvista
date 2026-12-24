"""Sync client for the read-only odds API.

One process-wide client. A 10s memo per (league, kind) so a board that calls
several fetchers makes one HTTP request. Failures return an empty list.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import ODDS_API_TIMEOUT_SECONDS, ODDS_API_TOKEN, ODDS_API_URL
from src.odds.parlay_main_lines import balance_score

logger = logging.getLogger(__name__)

_MEMO_SECONDS = 10.0
_CLOSING_MEMO_SECONDS = 600.0
_CLOSING_FINAL_SECONDS = 86400.0
_CLOSING_GAME_SECONDS = 60.0
_LOG_EVERY_SECONDS = 30.0
_memo: dict[tuple[str, str], tuple[float, list[dict[str, Any]]]] = {}
_boards_memo: dict[tuple[str, str], tuple[float, list[dict[str, Any]]]] = {}
_body_memo: dict[tuple[str, str], tuple[float, dict[str, Any] | None]] = {}
_closing_memo: dict[tuple[str, str, str, str, str, str], tuple[float, list[dict[str, Any]]]] = {}
_last_unavailable = 0.0
_http: httpx.Client | None = None

_FULL_GAME_MARKETS = {"moneyline", "run_line", "spread", "total", "total_runs", "team_total"}


def client() -> httpx.Client:
    global _http
    if _http is None:
        _http = httpx.Client(timeout=ODDS_API_TIMEOUT_SECONDS)
    return _http


def clear_memo() -> None:
    _memo.clear()
    _boards_memo.clear()
    _body_memo.clear()
    _closing_memo.clear()


def get_closing_quotes(
    league: str,
    date: str,
    *,
    event_id: str | None = None,
    tip: str | None = None,
    kind: str = "prop",
    upcoming: bool = False,
) -> list[dict[str, Any]]:
    """Closing lines for a slate. Empty when the odds API is down. Failures are not cached."""
    kind_name = kind.strip().lower() or "prop"
    key = (
        league.strip().lower(),
        date,
        event_id or "",
        tip or "",
        kind_name,
        "1" if upcoming else "0",
    )
    now = time.monotonic()
    cached = _closing_memo.get(key)
    if kind_name == "game":
        ttl = _CLOSING_GAME_SECONDS
    else:
        ttl = _CLOSING_FINAL_SECONDS if _tip_has_passed(tip) else _CLOSING_MEMO_SECONDS
    if cached is not None and now - cached[0] < ttl:
        return cached[1]
    rows = _fetch_closing(
        key[0],
        date,
        event_id=event_id,
        tip=tip,
        kind=kind_name,
        upcoming=upcoming,
    )
    if rows is None:
        return []
    _closing_memo[key] = (now, rows)
    return rows


def get_quotes(league: str, kind: str) -> list[dict[str, Any]]:
    """Quotes for one board family. Cached for 10 seconds, including failures."""
    key = (league.strip().lower(), kind)
    now = time.monotonic()
    cached = _memo.get(key)
    if cached is not None and now - cached[0] < _MEMO_SECONDS:
        return cached[1]
    quotes = _quotes_from_body(_quotes_body(key[0], kind), key[0], kind)
    _memo[key] = (now, quotes)
    return quotes


def get_boards(league: str, kind: str) -> list[dict[str, Any]]:
    """Board rows from ``/v1/quotes``, including the per-book ``stale`` flag.

    ``get_quotes`` still returns only the quotes list.
    """
    key = (league.strip().lower(), kind)
    now = time.monotonic()
    cached = _boards_memo.get(key)
    if cached is not None and now - cached[0] < _MEMO_SECONDS:
        return cached[1]
    boards = _boards_from_body(_quotes_body(key[0], kind))
    _boards_memo[key] = (now, boards)
    return boards


def legacy_rows(
    league: str,
    *,
    book: str | None,
    kind: str,
    shape: str,
    mains_only: bool = False,
) -> list[dict[str, Any]]:
    """Map API quotes onto the column names ``fetch_latest_*`` returns today."""
    league_name = league.strip().lower()
    quotes = [
        quote
        for quote in get_quotes(league_name, kind)
        if (book is None or quote.get("book") == book) and quote.get("kind", kind) == kind
    ]
    rows = [_project(quote, shape) for quote in quotes]
    rows = [row for row in rows if row is not None and _keep(row, shape, mains_only)]
    _attach_balance(rows)
    identity = _IDENTITY[shape]
    collapsed = _collapse(rows, identity)
    return [{column: row.get(column) for column in _COLUMNS[shape]} for row in collapsed]


def _quotes_body(league: str, kind: str) -> dict[str, Any] | None:
    """One ``/v1/quotes`` response per league and kind, shared by quotes and boards."""
    key = (league, kind)
    now = time.monotonic()
    cached = _body_memo.get(key)
    if cached is not None and now - cached[0] < _MEMO_SECONDS:
        return cached[1]
    body = _fetch_quotes_body(league, kind)
    _body_memo[key] = (now, body)
    return body


def _quotes_from_body(
    body: dict[str, Any] | None, league: str, kind: str
) -> list[dict[str, Any]]:
    if body is None:
        return []
    quotes = body.get("quotes")
    if not isinstance(quotes, list):
        _log_unavailable(league, kind)
        return []
    return [quote for quote in quotes if isinstance(quote, dict)]


def _boards_from_body(body: dict[str, Any] | None) -> list[dict[str, Any]]:
    if body is None:
        return []
    boards = body.get("boards")
    if not isinstance(boards, list):
        return []
    return [board for board in boards if isinstance(board, dict)]


def _fetch_quotes_body(league: str, kind: str) -> dict[str, Any] | None:
    headers = {}
    if ODDS_API_TOKEN:
        headers["Authorization"] = f"Bearer {ODDS_API_TOKEN}"
    try:
        response = client().get(
            f"{ODDS_API_URL}/v1/quotes",
            params={"league": league, "kind": kind},
            headers=headers,
        )
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict):
            raise ValueError("odds API response is not an object")
        quotes = body.get("quotes")
        if not isinstance(quotes, list):
            raise ValueError("odds API response has no quotes list")
        return body
    except Exception:
        _log_unavailable(league, kind)
        return None


def _fetch_closing(
    league: str,
    date: str,
    *,
    event_id: str | None,
    tip: str | None,
    kind: str = "prop",
    upcoming: bool = False,
) -> list[dict[str, Any]] | None:
    headers = {}
    if ODDS_API_TOKEN:
        headers["Authorization"] = f"Bearer {ODDS_API_TOKEN}"
    params: dict[str, str] = {"league": league, "date": date, "kind": kind}
    if event_id:
        params["event_id"] = event_id
    if tip:
        params["tip"] = tip
    if upcoming:
        params["upcoming"] = "true"
    try:
        response = client().get(
            f"{ODDS_API_URL}/v1/quotes/closing",
            params=params,
            headers=headers,
        )
        response.raise_for_status()
        body = response.json()
        outcomes = body.get("outcomes") if isinstance(body, dict) else None
        if not isinstance(outcomes, list):
            raise ValueError("odds API response has no outcomes list")
        return [row for row in outcomes if isinstance(row, dict)]
    except Exception:
        _log_unavailable(league, "closing")
        return None


def _tip_has_passed(tip: str | None) -> bool:
    if not tip:
        return False
    try:
        parsed = datetime.fromisoformat(tip.replace("Z", "+00:00"))
    except ValueError:
        return False
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed <= datetime.now(timezone.utc)


def _log_unavailable(league: str, kind: str) -> None:
    global _last_unavailable
    now = time.monotonic()
    if now - _last_unavailable < _LOG_EVERY_SECONDS:
        return
    _last_unavailable = now
    logger.warning("odds_api_unavailable league=%s kind=%s", league, kind)


def _project(quote: dict[str, Any], shape: str) -> dict[str, Any] | None:
    side = quote.get("side")
    if shape == "prizepicks" and side not in {None, "pick", "over"}:
        # PrizePicks projections are one row. A two-sided book is not this shape.
        if side != "pick":
            return None
    row: dict[str, Any] = {
        "league": quote.get("league"),
        "player_name": quote.get("subject_name"),
        "stat_type": quote.get("market_raw"),
        "stat_name": quote.get("market_raw"),
        "market_type": quote.get("market_raw"),
        "odds_type": quote.get("variant") or "standard",
        "line_score": _float(quote.get("line")),
        "side": side,
        "american_price": _int(quote.get("price_american")),
        "payout_multiplier": _float(quote.get("payout_multiplier")),
        "stake": _float(quote.get("stake")),
        "scraped_at": _time(quote.get("scraped_at")),
        "changed_at": _time(quote.get("changed_at")) or _time(quote.get("scraped_at")),
        "is_main": bool(quote.get("is_main")),
        "away_team": quote.get("away_team"),
        "home_team": quote.get("home_team"),
        "start_time": _time(quote.get("start_time")),
        "period": _period(quote.get("period")),
        "is_alternate": not bool(quote.get("is_main")),
        "team": quote.get("team") or quote.get("subject_name"),
        "points": _float(quote.get("line")),
        "matchup_id": quote.get("book_event_id"),
        "event_id": quote.get("book_event_id"),
        "sportsbook": quote.get("book"),
    }
    if shape == "prizepicks" and side != "pick":
        return None
    return row


def _keep(row: dict[str, Any], shape: str, mains_only: bool) -> bool:
    if mains_only and not row.get("is_main"):
        return False
    if shape == "pinnacle_team":
        return row.get("period") == 0 and row.get("is_alternate") is False
    if shape == "exchange_team":
        return str(row.get("market_type") or "") in _FULL_GAME_MARKETS
    return True


def _attach_balance(rows: list[dict[str, Any]]) -> None:
    """Lower balance_score is the more even line. Missing opposite side sorts last."""
    by_line: dict[tuple, int] = {}
    for row in rows:
        key = (
            row.get("player_name"),
            row.get("market_type") or row.get("stat_name") or row.get("stat_type"),
            row.get("line_score"),
            row.get("side"),
            row.get("sportsbook"),
            row.get("event_id"),
        )
        price = row.get("american_price")
        if isinstance(price, int):
            by_line[key] = price
    opposite = {"over": "under", "under": "over", "home": "away", "away": "home"}
    for row in rows:
        other = opposite.get(str(row.get("side") or ""))
        price = row.get("american_price")
        if other is None or not isinstance(price, int):
            row["_balance"] = float("inf")
            continue
        pair = by_line.get(
            (
                row.get("player_name"),
                row.get("market_type") or row.get("stat_name") or row.get("stat_type"),
                row.get("line_score"),
                other,
                row.get("sportsbook"),
                row.get("event_id"),
            )
        )
        if pair is None:
            row["_balance"] = float("inf")
        else:
            row["_balance"] = balance_score(price, pair)


def _collapse(rows: list[dict[str, Any]], identity: tuple[str, ...]) -> list[dict[str, Any]]:
    grouped: dict[tuple, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(tuple(row.get(column) for column in identity), []).append(row)
    chosen: list[dict[str, Any]] = []
    for group in grouped.values():
        chosen.append(min(group, key=_rank))
    return chosen


def _rank(row: dict[str, Any]) -> tuple:
    changed = row.get("changed_at")
    stamp = changed.timestamp() if isinstance(changed, datetime) else 0.0
    return (0 if row.get("is_main") else 1, row.get("_balance", float("inf")), -stamp)


def _float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _time(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _period(value: Any) -> int | None:
    if value is None or value == "":
        return 0
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


_IDENTITY = {
    "prizepicks": ("player_name", "stat_type", "odds_type"),
    "underdog": ("player_name", "stat_name", "side"),
    "book_prop": ("player_name", "market_type", "side"),
    "parlay": ("sportsbook", "player_name", "market_type", "side"),
    "exchange_prop": ("event_id", "player_name", "stat_name", "side"),
    "pinnacle_team": (
        "away_team",
        "home_team",
        "market_type",
        "period",
        "is_alternate",
        "side",
    ),
    "exchange_team": ("event_id", "market_type", "side"),
}

_COLUMNS = {
    "prizepicks": (
        "player_name",
        "stat_type",
        "line_score",
        "odds_type",
        "scraped_at",
        "start_time",
        "home_team",
        "away_team",
    ),
    "underdog": (
        "player_name",
        "stat_name",
        "line_score",
        "side",
        "american_price",
        "payout_multiplier",
        "scraped_at",
        "start_time",
        "home_team",
        "away_team",
    ),
    "book_prop": (
        "player_name",
        "market_type",
        "side",
        "line_score",
        "american_price",
        "scraped_at",
        "start_time",
        "home_team",
        "away_team",
    ),
    "parlay": (
        "sportsbook",
        "player_name",
        "market_type",
        "side",
        "line_score",
        "american_price",
        "scraped_at",
    ),
    "exchange_prop": (
        "player_name",
        "stat_name",
        "line_score",
        "side",
        "american_price",
        "stake",
        "scraped_at",
        "is_main",
        "start_time",
        "home_team",
        "away_team",
    ),
    "pinnacle_team": (
        "away_team",
        "home_team",
        "start_time",
        "market_type",
        "period",
        "is_alternate",
        "side",
        "team",
        "points",
        "american_price",
        "matchup_id",
    ),
    "exchange_team": (
        "away_team",
        "home_team",
        "start_time",
        "market_type",
        "side",
        "team",
        "points",
        "american_price",
        "event_id",
    ),
}
