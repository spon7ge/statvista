"""Postgres is authoritative. The read pool is separate from the scraper pool."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from sqlalchemy import text

logger = logging.getLogger(__name__)

_LIVE_QUOTES = """
    SELECT quote_key, league, kind, book, book_event_id, start_time,
           home_team, away_team, market_raw, period, subject_name, team,
           side, line, variant, is_main, pricing, price_american,
           price_decimal, price_prob, payout_multiplier, stake,
           line_updated_at, scraped_at, changed_at
    FROM odds.quote_current
    WHERE league = :league AND kind = :kind AND book = :book
      AND removed_at IS NULL
    ORDER BY quote_key
"""

_LATEST_BOARD = """
    SELECT scraped_at, completeness, n_quotes
    FROM odds.board_state
    WHERE league = :league AND kind = :kind AND book = :book
      AND completeness IN ('full', 'partial')
    ORDER BY scraped_at DESC
    LIMIT 1
"""

_BOARDS = """
    SELECT DISTINCT kind, book
    FROM odds.board_state
    WHERE league = :league
      AND completeness IN ('full', 'partial')
"""


class PgStore:
    def __init__(self, database_url: str | None) -> None:
        self.database_url = database_url
        self._engine: Any | None = None

    def _connect(self) -> Any:
        if not self.database_url:
            raise RuntimeError(
                "Postgres is not configured. Set DATABASE_URL, or POSTGRES_USER, "
                "POSTGRES_PASSWORD, and POSTGRES_DB."
            )
        if self._engine is None:
            from src.utils.db import get_engine

            self._engine = get_engine(pool_size=3, statement_timeout_ms=3000)
        return self._engine.connect()

    def status(self) -> str:
        try:
            with self._connect() as conn:
                conn.execute(text("SELECT 1"))
            return "ok"
        except Exception:
            logger.exception("odds api postgres ping failed")
            return "down"

    def members(self, league: str) -> list[tuple[str, str]]:
        with self._connect() as conn:
            rows = conn.execute(text(_BOARDS), {"league": league})
            return [(row[0], row[1]) for row in rows]

    def board(self, league: str, kind: str, book: str) -> dict[str, Any] | None:
        params = {"league": league, "kind": kind, "book": book}
        with self._connect() as conn:
            meta = conn.execute(text(_LATEST_BOARD), params).mappings().first()
            if meta is None:
                return None
            quotes = [
                _jsonable(dict(row))
                for row in conn.execute(text(_LIVE_QUOTES), params).mappings()
            ]
        scraped_at = meta["scraped_at"]
        return {
            "meta": {
                "scraped_at": scraped_at.isoformat()
                if isinstance(scraped_at, datetime)
                else scraped_at,
                "completeness": meta["completeness"],
                "n": meta["n_quotes"],
            },
            "quotes": quotes,
        }

    def close(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None


def _jsonable(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in row.items():
        if isinstance(value, datetime):
            out[key] = value.isoformat()
        else:
            out[key] = value
    return out
