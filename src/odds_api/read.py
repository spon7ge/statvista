"""Redis first, Postgres when that board is missing or Redis is down."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from src.odds_api.liveness import board_in_slate, is_stale, quote_still_pending
from src.odds_api.schemas import _parse_time, board_body, public_quote, strip_private
from src.odds_api.store_pg import PgStore
from src.odds_api.store_redis import RedisStore

logger = logging.getLogger(__name__)


@dataclass
class Loaded:
    boards: list[dict[str, Any]] = field(default_factory=list)
    quotes: list[dict[str, Any]] = field(default_factory=list)
    degraded: list[str] = field(default_factory=list)
    redis_status: str = "down"
    postgres_status: str = "down"
    unavailable: bool = False


def load_league(
    *,
    redis_store: RedisStore,
    pg_store: PgStore,
    league: str,
    now: datetime,
    stale_after_seconds: int,
    kind: str | None = None,
) -> Loaded:
    redis_status = redis_store.status()
    loaded = Loaded(redis_status=redis_status)
    members, degraded, redis_status = _members(redis_store, pg_store, league, redis_status)
    loaded.redis_status = redis_status
    loaded.degraded = degraded
    if members is None:
        loaded.postgres_status = "down"
        loaded.unavailable = True
        return loaded
    postgres_needed = False
    attempted = 0
    failed = 0
    for board_kind, book in sorted(members):
        if kind is not None and board_kind != kind:
            continue
        attempted += 1
        payload, store = _payload(
            redis_store, pg_store, league, board_kind, book, redis_status, loaded.degraded
        )
        if payload is None:
            if store == "down":
                failed += 1
                postgres_needed = True
                if "postgres_unavailable" not in loaded.degraded:
                    loaded.degraded.append("postgres_unavailable")
            continue
        if store == "postgres":
            postgres_needed = True
        scraped_at = _parse_time((payload.get("meta") or {}).get("scraped_at"))
        if scraped_at is None:
            continue
        served = board_in_slate(scraped_at, now)
        stale = is_stale(scraped_at, now, stale_after_seconds)
        quotes = _pending_quotes(payload.get("quotes") or [], now) if served else []
        loaded.boards.append(
            board_body(
                book=book,
                kind=board_kind,
                scraped_at=scraped_at,
                now=now,
                completeness=str((payload.get("meta") or {}).get("completeness") or "full"),
                n=len(quotes),
                served=served,
                store=store,
                stale=stale,
            )
        )
        for quote in quotes:
            quote["_stale"] = stale
            loaded.quotes.append(quote)
    if attempted and failed == attempted and not loaded.boards:
        loaded.postgres_status = "down"
        loaded.unavailable = True
        return loaded
    if postgres_needed or redis_status != "ok":
        loaded.postgres_status = pg_store.status()
    else:
        loaded.postgres_status = "ok"
    return loaded


def _members(
    redis_store: RedisStore,
    pg_store: PgStore,
    league: str,
    redis_status: str,
) -> tuple[list[tuple[str, str]] | None, list[str], str]:
    if redis_status == "ok":
        found = redis_store.members(league)
        if found:
            return found, [], redis_status
        if found is None:
            redis_status = "down"
        # An empty set is also what a flush looks like. Postgres still has the board.
    if redis_status == "down":
        degraded = ["redis_unavailable"]
    else:
        degraded = []
    try:
        return pg_store.members(league), degraded, redis_status
    except Exception:
        logger.exception("odds api postgres members failed league=%s", league)
        return None, degraded, redis_status


def _payload(
    redis_store: RedisStore,
    pg_store: PgStore,
    league: str,
    kind: str,
    book: str,
    redis_status: str,
    degraded: list[str],
) -> tuple[dict[str, Any] | None, str]:
    if redis_status == "ok":
        try:
            cached = redis_store.board(league, kind, book)
        except Exception:
            logger.exception("odds api redis board failed %s:%s:%s", league, kind, book)
            if "redis_unavailable" not in degraded:
                degraded.append("redis_unavailable")
        else:
            if cached is not None:
                return cached, "redis"
    try:
        return pg_store.board(league, kind, book), "postgres"
    except Exception:
        logger.exception("odds api postgres board failed %s:%s:%s", league, kind, book)
        return None, "down"


def _pending_quotes(quotes: list[Any], now: datetime) -> list[dict[str, Any]]:
    pending: list[dict[str, Any]] = []
    for raw in quotes:
        if not isinstance(raw, dict):
            continue
        public = public_quote(raw)
        if quote_still_pending(public.get("_start"), now):
            pending.append(public)
    return pending


def visible_quotes(
    quotes: list[dict[str, Any]],
    *,
    books: set[str] | None,
    mains_only: bool,
    include_stale: bool,
    event_id: str | None,
) -> list[dict[str, Any]]:
    chosen: list[dict[str, Any]] = []
    for quote in quotes:
        if books is not None and quote.get("book") not in books:
            continue
        if mains_only and not quote.get("is_main"):
            continue
        if not include_stale and quote.get("_stale"):
            continue
        if event_id is not None and quote.get("book_event_id") != event_id:
            continue
        chosen.append(strip_private(quote))
    return chosen
