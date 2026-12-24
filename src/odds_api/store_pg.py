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


# One read. A line is its own quote, so the close is the line still live at tip.
# Main wins. If none is main, the more balanced price wins, then the latest scrape.
_CLOSING = """
WITH on_slate AS (
    SELECT
        c.quote_id,
        c.quote_key,
        c.book,
        c.book_event_id,
        c.market_raw,
        c.subject_name,
        c.side,
        c.home_team,
        c.away_team,
        CASE
            WHEN c.start_time IS NULL THEN CAST(:tip AS timestamptz)
            WHEN CAST(:tip AS timestamptz) IS NULL THEN c.start_time
            ELSE LEAST(c.start_time, CAST(:tip AS timestamptz))
        END AS tip_at
    FROM odds.quote_current c
    WHERE c.league = :league
      AND c.kind = :kind
      AND (c.start_time AT TIME ZONE 'America/New_York')::date = CAST(:slate AS date)
      AND (CAST(:event_id AS text) IS NULL OR c.book_event_id = CAST(:event_id AS text))
      AND (
            CAST(:books AS text) IS NULL
            OR c.book = ANY(string_to_array(CAST(:books AS text), ','))
          )
),
tipped AS (
    SELECT * FROM on_slate
    WHERE tip_at IS NOT NULL
      AND (
            tip_at <= CAST(:now AS timestamptz)
            OR (
                CAST(:upcoming AS boolean)
                AND tip_at > CAST(:now AS timestamptz)
            )
          )
),
hist AS (
    SELECT
        t.quote_id,
        t.quote_key,
        t.book,
        t.book_event_id,
        t.market_raw,
        t.subject_name,
        t.side,
        t.home_team,
        t.away_team,
        h.scraped_at,
        h.change_type,
        h.line,
        h.is_main,
        h.price_american,
        ROW_NUMBER() OVER (
            PARTITION BY t.quote_id
            ORDER BY h.scraped_at DESC
        ) AS latest_before_tip
    FROM tipped t
    JOIN odds.quote_history h
      ON h.quote_id = t.quote_id
     AND h.scraped_at <= t.tip_at
),
at_tip AS (
    SELECT * FROM hist
    WHERE latest_before_tip = 1
      AND change_type <> 'remove'
),
paired AS (
    SELECT
        a.*,
        CASE
            WHEN a.price_american IS NULL OR opp.price_american IS NULL THEN NULL
            ELSE
                abs(a.price_american - (-110)) + abs(opp.price_american - (-110))
                + abs(
                    CASE
                        WHEN a.price_american >= 100 THEN 100.0 / (a.price_american + 100.0)
                        WHEN a.price_american <= -100 THEN abs(a.price_american)::numeric / (abs(a.price_american) + 100.0)
                        ELSE 0.5
                    END - 0.5
                )
                + abs(
                    CASE
                        WHEN opp.price_american >= 100 THEN 100.0 / (opp.price_american + 100.0)
                        WHEN opp.price_american <= -100 THEN abs(opp.price_american)::numeric / (abs(opp.price_american) + 100.0)
                        ELSE 0.5
                    END - 0.5
                )
        END AS balance
    FROM at_tip a
    LEFT JOIN at_tip opp
      ON opp.book = a.book
     AND opp.book_event_id IS NOT DISTINCT FROM a.book_event_id
     AND opp.market_raw = a.market_raw
     AND opp.subject_name IS NOT DISTINCT FROM a.subject_name
     AND opp.line IS NOT DISTINCT FROM a.line
     AND opp.side = CASE a.side
            WHEN 'over' THEN 'under'
            WHEN 'under' THEN 'over'
            WHEN 'home' THEN 'away'
            WHEN 'away' THEN 'home'
            ELSE NULL
        END
),
ranked AS (
    SELECT
        paired.*,
        ROW_NUMBER() OVER (
            PARTITION BY book, book_event_id, market_raw, subject_name, side
            ORDER BY
                (is_main IS TRUE) DESC,
                CASE WHEN is_main IS TRUE THEN 0 ELSE balance END ASC NULLS LAST,
                scraped_at DESC
        ) AS pick
    FROM paired
),
opens AS (
    SELECT
        hist.*,
        ROW_NUMBER() OVER (
            PARTITION BY book, book_event_id, market_raw, subject_name, side
            ORDER BY scraped_at ASC
        ) AS open_rank
    FROM hist
    WHERE change_type = 'open'
),
grouped AS (
    SELECT
        book,
        book_event_id,
        market_raw,
        subject_name,
        side,
        GREATEST(COUNT(DISTINCT quote_id) - 1, 0) AS moves
    FROM hist
    GROUP BY book, book_event_id, market_raw, subject_name, side
)
SELECT
    g.book,
    g.book_event_id,
    g.market_raw,
    g.subject_name,
    g.side,
    COALESCE(c.home_team, o.home_team) AS home_team,
    COALESCE(c.away_team, o.away_team) AS away_team,
    o.quote_key AS open_quote_key,
    o.line AS open_line,
    o.price_american AS open_price,
    o.scraped_at AS open_scraped_at,
    c.quote_key AS close_quote_key,
    c.line AS close_line,
    c.price_american AS close_price,
    c.is_main AS close_is_main,
    c.scraped_at AS close_scraped_at,
    g.moves
FROM grouped g
LEFT JOIN opens o
  ON o.book = g.book
 AND o.book_event_id IS NOT DISTINCT FROM g.book_event_id
 AND o.market_raw = g.market_raw
 AND o.subject_name IS NOT DISTINCT FROM g.subject_name
 AND o.side = g.side
 AND o.open_rank = 1
LEFT JOIN ranked c
  ON c.book = g.book
 AND c.book_event_id IS NOT DISTINCT FROM g.book_event_id
 AND c.market_raw = g.market_raw
 AND c.subject_name IS NOT DISTINCT FROM g.subject_name
 AND c.side = g.side
 AND c.pick = 1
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

    def closing(
        self,
        *,
        league: str,
        kind: str,
        slate: str,
        now: datetime,
        event_id: str | None = None,
        tip: datetime | None = None,
        books: str | None = None,
        upcoming: bool = False,
    ) -> list[dict[str, Any]]:
        params = {
            "league": league,
            "kind": kind,
            "slate": slate,
            "now": now,
            "event_id": event_id,
            "tip": tip,
            "books": books,
            "upcoming": upcoming,
        }
        with self._connect() as conn:
            rows = conn.execute(text(_CLOSING), params).mappings()
            return [_closing_row(dict(row)) for row in rows]

    def close(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None


def _num(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


def _closing_row(row: dict[str, Any]) -> dict[str, Any]:
    opened = None
    if row.get("open_quote_key"):
        opened = {
            "quote_key": row["open_quote_key"],
            "line": _num(row.get("open_line")),
            "price_american": row.get("open_price"),
            "scraped_at": _iso(row.get("open_scraped_at")),
        }
    closed = None
    if row.get("close_quote_key"):
        closed = {
            "quote_key": row["close_quote_key"],
            "line": _num(row.get("close_line")),
            "price_american": row.get("close_price"),
            "is_main": row.get("close_is_main"),
            "scraped_at": _iso(row.get("close_scraped_at")),
        }
    return {
        "book": row["book"],
        "book_event_id": row.get("book_event_id"),
        "market_raw": row["market_raw"],
        "subject_name": row.get("subject_name"),
        "side": row["side"],
        "home_team": row.get("home_team"),
        "away_team": row.get("away_team"),
        "open": opened,
        "closing": closed,
        "moves": int(row.get("moves") or 0),
    }


def _iso(value: Any) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _jsonable(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in row.items():
        if isinstance(value, datetime):
            out[key] = value.isoformat()
        else:
            out[key] = value
    return out
