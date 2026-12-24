"""GET /v1. Bearer auth on every route except health."""

from __future__ import annotations

import hmac
import logging
from datetime import date, datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from src.odds.normalize.schema import BOOKS, LEAGUES
from src.odds_api.read import load_league, visible_quotes
from src.odds_api.schemas import dump_boards, dump_closing, dump_health, dump_quotes

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        self.status = status
        self.code = code
        self.message = message


def error_body(exc: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


def _now(request: Request) -> datetime:
    clock = getattr(request.app.state, "clock", None)
    if clock is None:
        return datetime.now(timezone.utc)
    return clock()


def _authorized(request: Request) -> None:
    token = request.app.state.settings.token
    if not token:
        return
    header = request.headers.get("authorization", "")
    presented = header.removeprefix("Bearer ").strip() if header.startswith("Bearer ") else ""
    try:
        matches = bool(presented) and hmac.compare_digest(presented, token)
    except (TypeError, ValueError):
        matches = False
    if not matches:
        raise ApiError(401, "unauthorized", "Bearer token is required")


def _flag(name: str, raw: str | None, default: bool) -> bool:
    if raw is None or raw == "":
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes"}:
        return True
    if value in {"0", "false", "no"}:
        return False
    raise ApiError(400, "bad_param", f"{name} must be true or false")


def _league(raw: str | None) -> str:
    league = (raw or "").strip().lower()
    if league not in LEAGUES:
        raise ApiError(400, "bad_param", "league must be mlb, nba, wnba, or nfl")
    return league


def _kind(raw: str | None) -> str:
    kind = (raw or "").strip().lower()
    if kind not in {"prop", "game"}:
        raise ApiError(400, "bad_param", "kind must be prop or game")
    return kind


def _books(raw: str | None) -> set[str] | None:
    if raw is None or raw.strip() == "":
        return None
    books = {part.strip().lower() for part in raw.split(",") if part.strip()}
    unknown = sorted(books - BOOKS)
    if unknown:
        raise ApiError(400, "bad_param", f"unknown book {unknown[0]}")
    return books


@router.get("/health")
def health(request: Request) -> JSONResponse:
    redis_status = request.app.state.redis_store.status()
    postgres_status = request.app.state.pg_store.status()
    body = {"redis": redis_status, "postgres": postgres_status}
    up = redis_status == "ok" or postgres_status == "ok"
    return JSONResponse(status_code=200 if up else 503, content=dump_health(body))


@router.get("/boards")
def boards(request: Request, league: str | None = None) -> JSONResponse:
    _authorized(request)
    league_name = _league(league)
    loaded = _load(request, league_name, kind=None)
    if loaded is None:
        raise ApiError(503, "store_unavailable", "Redis and Postgres are both unavailable")
    return JSONResponse(
        content=_dump(
            dump_boards,
            {
                "league": league_name,
                "as_of": _now(request).isoformat(),
                "degraded": loaded.degraded,
                "boards": loaded.boards,
            },
        )
    )


@router.get("/quotes")
def quotes(
    request: Request,
    league: str | None = None,
    kind: str | None = None,
    books: str | None = None,
    mains_only: str | None = None,
    include_stale: str | None = None,
    event_id: str | None = None,
) -> JSONResponse:
    _authorized(request)
    league_name = _league(league)
    kind_name = _kind(kind)
    book_filter = _books(books)
    mains = _flag("mains_only", mains_only, False)
    keep_stale = _flag("include_stale", include_stale, True)
    event = event_id.strip() if event_id else None
    loaded = _load(request, league_name, kind=kind_name)
    if loaded is None:
        raise ApiError(503, "store_unavailable", "Redis and Postgres are both unavailable")
    visible = visible_quotes(
        loaded.quotes,
        books=book_filter,
        mains_only=mains,
        include_stale=keep_stale,
        event_id=event,
    )
    counts: dict[str, int] = {}
    for quote in visible:
        counts[str(quote.get("book"))] = counts.get(str(quote.get("book")), 0) + 1
    board_rows = []
    for board in loaded.boards:
        row = dict(board)
        row["n"] = counts.get(board["book"], 0)
        board_rows.append(row)
    return JSONResponse(
        content=_dump(
            dump_quotes,
            {
                "league": league_name,
                "kind": kind_name,
                "as_of": _now(request).isoformat(),
                "degraded": loaded.degraded,
                "boards": board_rows,
                "quotes": visible,
            },
        )
    )


def _date(raw: str | None) -> str:
    if raw is None or raw.strip() == "":
        raise ApiError(400, "bad_param", "date is required")
    try:
        date.fromisoformat(raw.strip())
    except ValueError as exc:
        raise ApiError(400, "bad_param", "date must be YYYY-MM-DD") from exc
    return raw.strip()


def _tip(raw: str | None, event_id: str | None) -> datetime | None:
    if raw is None or raw.strip() == "":
        return None
    if not event_id:
        raise ApiError(400, "bad_param", "tip is only valid with event_id")
    try:
        parsed = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ApiError(400, "bad_param", "tip must be ISO8601") from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


@router.get("/quotes/closing")
def quotes_closing(
    request: Request,
    league: str | None = None,
    date: str | None = None,
    kind: str | None = None,
    books: str | None = None,
    event_id: str | None = None,
    tip: str | None = None,
    upcoming: str | None = None,
) -> JSONResponse:
    """Closing lines from Postgres history. This does not read Redis."""
    _authorized(request)
    league_name = _league(league)
    slate = _date(date)
    kind_name = _kind(kind or "prop")
    book_filter = _books(books)
    event = event_id.strip() if event_id else None
    tip_at = _tip(tip, event)
    include_upcoming = _flag("upcoming", upcoming, False)
    book_csv = ",".join(sorted(book_filter)) if book_filter else None
    try:
        outcomes = request.app.state.pg_store.closing(
            league=league_name,
            kind=kind_name,
            slate=slate,
            now=_now(request),
            event_id=event,
            tip=tip_at,
            books=book_csv,
            upcoming=include_upcoming,
        )
    except Exception as exc:
        logger.exception("closing quotes unavailable")
        raise ApiError(503, "store_unavailable", "Postgres is unavailable") from exc
    return JSONResponse(
        content=_dump(
            dump_closing,
            {
                "league": league_name,
                "kind": kind_name,
                "date": slate,
                "outcomes": outcomes,
            },
        )
    )


def _load(request: Request, league: str, *, kind: str | None):
    settings = request.app.state.settings
    loaded = load_league(
        redis_store=request.app.state.redis_store,
        pg_store=request.app.state.pg_store,
        league=league,
        now=_now(request),
        stale_after_seconds=settings.stale_after_seconds,
        kind=kind,
    )
    if loaded.unavailable or (
        loaded.redis_status != "ok" and loaded.postgres_status != "ok" and not loaded.boards
    ):
        return None
    return loaded


def _dump(formatter, body: dict) -> dict:
    try:
        return formatter(body)
    except ValidationError as exc:
        raise ApiError(503, "store_unavailable", "a stored quote could not be read") from exc
