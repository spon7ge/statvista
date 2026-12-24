"""Publish one scrape into Postgres and the Redis projection.

Postgres is authoritative. Redis is a replaceable cache of the live board.
A failure in either store is logged and swallowed so a scraper run still
writes its snapshot file.

``ODDS_INGEST_ENABLED`` defaults to off. The odds container turns it on.
"""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Sequence

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from src.odds.normalize.finalize import finalize_board
from src.odds.normalize.keys import quote_key
from src.odds.normalize.schema import NormalizedQuote

logger = logging.getLogger(__name__)

_REDIS_TTL_SECONDS = 86400
_REMOVED_LOOKBACK = timedelta(days=2)
_COMPARE = (
    "price_american",
    "price_decimal",
    "price_prob",
    "payout_multiplier",
    "is_main",
)
_TRUTHY = {"1", "true", "yes"}


@dataclass(frozen=True, slots=True)
class IngestResult:
    league: str
    kind: str
    book: str
    scraped_at: datetime
    run_id: str
    completeness: str
    n: int
    opened: int
    changed: int
    removed: int
    redis_ok: bool
    history_ok: bool
    pg_ms: int
    redis_ms: int


def ingest_enabled() -> bool:
    return os.environ.get("ODDS_INGEST_ENABLED", "0").strip().lower() in _TRUTHY


def publish(
    league: str,
    book: str,
    rows_or_quotes: Sequence[NormalizedQuote],
    *,
    scraped_at: datetime,
    completeness: str = "full",
    kinds: tuple[str, ...] = (),
) -> list[IngestResult] | None:
    """Finalize quotes and replace each board this call owns.

    ``kinds`` names the boards an empty list still has to record. A call that
    carries both prop and game quotes writes both boards. Returns ``None``
    when ingest is off. Does not raise.
    """
    if not ingest_enabled():
        return None
    try:
        return _publish(
            league,
            book,
            rows_or_quotes,
            scraped_at=scraped_at,
            completeness=completeness,
            kinds=kinds,
        )
    except Exception:
        logger.exception("odds ingest failed league=%s book=%s", league, book)
        return None


def clear_league(league: str, *, scraped_at: datetime) -> bool:
    """Drop a league's live quotes after PropLine lists no upcoming games.

    Empty publishes leave the last board in place, so a leftover scraper board
    would otherwise stay visible through the rest of the slate.
    """
    if not ingest_enabled():
        logger.error("ODDS_INGEST_ENABLED is off, so %s boards were not cleared", league)
        return False
    engine = _engine()
    if engine is None:
        logger.error("odds clear league=%s failed: Postgres is unavailable", league)
        return False
    run_id = str(uuid.uuid4())
    boards: set[tuple[str, str]] = set()
    try:
        with engine.begin() as conn:
            rows = list(
                conn.execute(
                    text(
                        """
                        SELECT quote_id, kind, book
                        FROM odds.quote_current
                        WHERE league = :league AND removed_at IS NULL
                        """
                    ),
                    {"league": league},
                ).mappings()
            )
            for row in rows:
                boards.add((str(row["kind"]), str(row["book"])))
                conn.execute(
                    text(
                        """
                        UPDATE odds.quote_current
                        SET removed_at = :scraped_at, changed_at = :scraped_at
                        WHERE quote_id = :quote_id
                        """
                    ),
                    {"scraped_at": scraped_at, "quote_id": row["quote_id"]},
                )
                _insert_history_removed(conn, row, scraped_at, run_id)
    except Exception:
        logger.exception("odds clear league=%s failed", league)
        return False
    _clear_redis_league(league, boards)
    logger.info("odds clear league=%s boards=%s quotes=%s", league, len(boards), len(rows))
    return True


def maintain() -> int:
    """Delete quote history older than ``ODDS_HISTORY_RETENTION_DAYS`` (365)."""
    days = _retention_days()
    engine = _engine()
    if engine is None:
        raise RuntimeError(
            "Postgres is not configured. Set DATABASE_URL, or POSTGRES_USER, "
            "POSTGRES_PASSWORD, and POSTGRES_DB."
        )
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with engine.begin() as conn:
        result = conn.execute(
            text("DELETE FROM odds.quote_history WHERE scraped_at < :cutoff"),
            {"cutoff": cutoff},
        )
    deleted = int(result.rowcount or 0)
    logger.info("odds maintain deleted=%s older_than_days=%s", deleted, days)
    return deleted


def publish_kalshi_snapshots(
    props_games: Sequence[dict[str, Any]],
    team_games: Sequence[dict[str, Any]],
    *,
    league: str,
    fetched_at: datetime | str | None,
) -> None:
    """Publish Kalshi prop and game boards from the snapshot writer."""
    _publish_writer(
        league,
        "kalshi",
        fetched_at,
        kinds=("prop", "game"),
        build=lambda when: _kalshi_quotes(props_games, team_games, league=league, scraped_at=when),
    )


def publish_polymarket_snapshots(
    props_games: Sequence[dict[str, Any]],
    team_games: Sequence[dict[str, Any]],
    *,
    league: str,
    fetched_at: datetime | str | None,
) -> None:
    """Publish Polymarket prop and game boards from the snapshot writer."""
    _publish_writer(
        league,
        "polymarket",
        fetched_at,
        kinds=("prop", "game"),
        build=lambda when: _polymarket_quotes(
            props_games, team_games, league=league, scraped_at=when
        ),
    )


def publish_bovada_snapshots(
    games: Sequence[dict[str, Any]],
    *,
    league: str,
    fetched_at: datetime | str | None,
) -> None:
    """Publish Bovada prop and game boards from the snapshot writer."""
    _publish_writer(
        league,
        "bovada",
        fetched_at,
        kinds=("prop", "game"),
        build=lambda when: _bovada_quotes(games, league=league, scraped_at=when),
    )


def publish_team_lines(
    league: str,
    book: str,
    game_lines: Sequence[dict[str, Any]],
    *,
    fetched_at: datetime | str | None,
) -> None:
    """Publish one PrizePicks or Underdog game board. Props stay on the loader."""
    _publish_writer(
        league,
        book,
        fetched_at,
        kinds=("game",),
        build=lambda when: _team_line_quotes(
            game_lines, league=league, book=book, scraped_at=when
        ),
    )


def _publish_writer(
    league: str,
    book: str,
    fetched_at: datetime | str | None,
    *,
    kinds: tuple[str, ...],
    build: Any,
) -> None:
    try:
        league_norm = str(league or "").strip().lower()
        if league_norm not in {"mlb", "nba", "wnba", "nfl", "tennis"}:
            logger.error("odds ingest skipped league=%s book=%s", league, book)
            return
        when = _parse_scraped_at(fetched_at)
        publish(league_norm, book, build(when), scraped_at=when, kinds=kinds)
    except Exception:
        logger.exception("odds ingest failed league=%s book=%s", league, book)


def _kalshi_quotes(
    props_games: Sequence[dict[str, Any]],
    team_games: Sequence[dict[str, Any]],
    *,
    league: str,
    scraped_at: datetime,
) -> list[NormalizedQuote]:
    from src.odds.normalize.mappers import kalshi_props_to_quotes, kalshi_team_to_quotes

    quotes = kalshi_props_to_quotes(list(props_games), league=league, scraped_at=scraped_at)
    quotes.extend(kalshi_team_to_quotes(list(team_games), league=league, scraped_at=scraped_at))
    return quotes


def _polymarket_quotes(
    props_games: Sequence[dict[str, Any]],
    team_games: Sequence[dict[str, Any]],
    *,
    league: str,
    scraped_at: datetime,
) -> list[NormalizedQuote]:
    from src.odds.normalize.mappers import (
        polymarket_props_to_quotes,
        polymarket_team_to_quotes,
    )

    quotes = polymarket_props_to_quotes(
        list(props_games), league=league, scraped_at=scraped_at
    )
    quotes.extend(
        polymarket_team_to_quotes(list(team_games), league=league, scraped_at=scraped_at)
    )
    return quotes


def _bovada_quotes(
    games: Sequence[dict[str, Any]],
    *,
    league: str,
    scraped_at: datetime,
) -> list[NormalizedQuote]:
    from src.odds.normalize.mappers import bovada_props_to_quotes, bovada_team_to_quotes

    quotes = bovada_props_to_quotes(list(games), league=league, scraped_at=scraped_at)
    quotes.extend(bovada_team_to_quotes(list(games), league=league, scraped_at=scraped_at))
    return quotes


def _team_line_quotes(
    game_lines: Sequence[dict[str, Any]],
    *,
    league: str,
    book: str,
    scraped_at: datetime,
) -> list[NormalizedQuote]:
    from src.odds.normalize.mappers import team_line_rows_to_quotes

    return team_line_rows_to_quotes(
        list(game_lines),
        book=book,
        league=league,
        scraped_at=scraped_at,
    )


def _parse_scraped_at(value: datetime | str | None) -> datetime:
    if isinstance(value, datetime):
        return _aware(value)
    if isinstance(value, str) and value.strip():
        return _aware(datetime.fromisoformat(value.replace("Z", "+00:00")))
    return datetime.now(timezone.utc)


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="python -m src.odds.ingest")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("maintain", help="Delete quote history past the retention window.")
    args = parser.parse_args(argv)
    if args.command == "maintain":
        maintain()
        return 0
    return 2


def _publish(
    league: str,
    book: str,
    rows_or_quotes: Sequence[NormalizedQuote],
    *,
    scraped_at: datetime,
    completeness: str,
    kinds: tuple[str, ...],
) -> list[IngestResult]:
    if completeness not in {"full", "partial"}:
        raise ValueError(f"completeness must be full or partial, got {completeness!r}")
    when = _aware(scraped_at)
    quotes = finalize_board(list(rows_or_quotes))
    by_kind: dict[str, list[NormalizedQuote]] = {}
    for quote in quotes:
        by_kind.setdefault(quote.kind, []).append(quote)
    board_kinds = list(kinds) if kinds else list(by_kind)
    if not board_kinds:
        return []
    run_id = str(uuid.uuid4())
    engine = _engine()
    results: list[IngestResult] = []
    for kind in board_kinds:
        results.append(
            _publish_board(
                engine,
                league=league.strip().lower(),
                kind=kind,
                book=book,
                quotes=by_kind.get(kind, []),
                scraped_at=when,
                run_id=run_id,
                completeness=completeness,
            )
        )
    return results


def _publish_board(
    engine: Engine | None,
    *,
    league: str,
    kind: str,
    book: str,
    quotes: list[NormalizedQuote],
    scraped_at: datetime,
    run_id: str,
    completeness: str,
) -> IngestResult:
    board = f"{league}:{kind}:{book}"
    started = time.perf_counter()
    opened = changed = removed = 0
    stored = completeness
    history_ok = False
    redis_ok = False
    live_payload: list[dict[str, Any]] | None = None
    pg_failed = engine is None

    if engine is not None:
        try:
            with engine.begin() as conn:
                conn.execute(
                    text("SELECT pg_advisory_xact_lock(hashtext(:board))"),
                    {"board": board},
                )
                previous = conn.execute(
                    text(
                        """
                        SELECT max(scraped_at) FROM odds.board_state
                        WHERE league = :league AND kind = :kind AND book = :book
                        """
                    ),
                    {"league": league, "kind": kind, "book": book},
                ).scalar()
                if previous is not None and scraped_at <= previous:
                    _insert_board_state(
                        conn,
                        league=league,
                        kind=kind,
                        book=book,
                        scraped_at=scraped_at,
                        run_id=run_id,
                        completeness="rejected",
                        n_quotes=len(quotes),
                        opened=0,
                        changed=0,
                        removed=0,
                        redis_ok=False,
                        duration_ms=0,
                    )
                    stored = "rejected"
                elif not quotes:
                    _insert_board_state(
                        conn,
                        league=league,
                        kind=kind,
                        book=book,
                        scraped_at=scraped_at,
                        run_id=run_id,
                        completeness="empty",
                        n_quotes=0,
                        opened=0,
                        changed=0,
                        removed=0,
                        redis_ok=False,
                        duration_ms=0,
                    )
                    stored = "empty"
                else:
                    opened, changed, removed = _diff_board(
                        conn,
                        league=league,
                        kind=kind,
                        book=book,
                        quotes=quotes,
                        scraped_at=scraped_at,
                        run_id=run_id,
                        completeness=completeness,
                    )
                    live_payload = _select_live(conn, league, kind, book)
                    _insert_board_state(
                        conn,
                        league=league,
                        kind=kind,
                        book=book,
                        scraped_at=scraped_at,
                        run_id=run_id,
                        completeness=completeness,
                        n_quotes=len(quotes),
                        opened=opened,
                        changed=changed,
                        removed=removed,
                        redis_ok=False,
                        duration_ms=0,
                    )
                    history_ok = True
        except Exception:
            pg_failed = True
            logger.exception("history_gap board=%s", board)
    else:
        logger.error("history_gap board=%s", board)

    pg_ms = int((time.perf_counter() - started) * 1000)
    redis_started = time.perf_counter()
    # An empty list must not replace the board. Postgres records that as
    # ``empty``, but a database outage never gets that far. Skip Redis either way.
    if not quotes and stored != "rejected":
        stored = "empty"
    if stored in {"rejected", "empty"} or _newer_board_committed(
        engine, league, kind, book, scraped_at
    ):
        redis_ms = 0
    else:
        redis_ok = _write_redis(
            league=league,
            kind=kind,
            book=book,
            quotes=quotes,
            live_payload=live_payload,
            scraped_at=scraped_at,
            run_id=run_id,
            completeness=completeness,
            history_ok=history_ok and not pg_failed,
        )
        redis_ms = int((time.perf_counter() - redis_started) * 1000)
        if history_ok and engine is not None:
            _mark_redis(engine, league, kind, book, scraped_at, redis_ok, pg_ms + redis_ms)

    logger.info(
        "odds ingest board=%s n=%s opened=%s changed=%s removed=%s completeness=%s pg_ms=%s redis_ms=%s redis_ok=%s",
        board,
        len(quotes),
        opened,
        changed,
        removed,
        stored,
        pg_ms,
        redis_ms,
        str(redis_ok).lower(),
    )
    return IngestResult(
        league=league,
        kind=kind,
        book=book,
        scraped_at=scraped_at,
        run_id=run_id,
        completeness=stored,
        n=len(quotes),
        opened=opened,
        changed=changed,
        removed=removed,
        redis_ok=redis_ok,
        history_ok=history_ok and not pg_failed,
        pg_ms=pg_ms,
        redis_ms=redis_ms,
    )


def _diff_board(
    conn: Connection,
    *,
    league: str,
    kind: str,
    book: str,
    quotes: list[NormalizedQuote],
    scraped_at: datetime,
    run_id: str,
    completeness: str,
) -> tuple[int, int, int]:
    cutoff = scraped_at - _REMOVED_LOOKBACK
    rows = conn.execute(
        text(
            """
            SELECT quote_id, quote_key, removed_at, changed_at, first_seen_at,
                   price_american, price_decimal, price_prob, payout_multiplier, is_main
            FROM odds.quote_current
            WHERE league = :league AND kind = :kind AND book = :book
              AND (removed_at IS NULL OR removed_at >= :cutoff)
            """
        ),
        {"league": league, "kind": kind, "book": book, "cutoff": cutoff},
    ).mappings()
    existing = {row["quote_key"]: row for row in rows}
    incoming = {quote_key(quote): quote for quote in quotes}
    opened = changed = removed = 0

    for key, quote in incoming.items():
        current = existing.get(key)
        if current is None:
            # Removals older than the lookback stay in quote_current. The key
            # is unique, so inserting them again rolls this board back.
            current = _quote_by_key(conn, key)
        if current is None:
            quote_id = _insert_quote(conn, quote, scraped_at, removed_at=None)
            _insert_history(conn, quote_id, quote, scraped_at, run_id, "open")
            opened += 1
            continue
        if current["removed_at"] is not None:
            _update_quote(conn, quote, scraped_at, removed_at=None, changed=True)
            _insert_history(conn, current["quote_id"], quote, scraped_at, run_id, "reopen")
            opened += 1
            continue
        price_changed = not _same_price(current, quote)
        _update_quote(conn, quote, scraped_at, removed_at=None, changed=price_changed)
        if price_changed:
            _insert_history(conn, current["quote_id"], quote, scraped_at, run_id, "change")
            changed += 1

    if completeness == "full":
        for key, current in existing.items():
            if current["removed_at"] is not None or key in incoming:
                continue
            conn.execute(
                text(
                    """
                    UPDATE odds.quote_current
                    SET removed_at = :scraped_at, changed_at = :scraped_at
                    WHERE quote_id = :quote_id
                    """
                ),
                {"scraped_at": scraped_at, "quote_id": current["quote_id"]},
            )
            _insert_history_removed(conn, current, scraped_at, run_id)
            removed += 1
    return opened, changed, removed


def _same_price(current: Any, quote: NormalizedQuote) -> bool:
    for field in _COMPARE:
        if not _equal(current[field], getattr(quote, field)):
            return False
    return True


def _equal(left: Any, right: Any) -> bool:
    if left is None or right is None:
        return left is None and right is None
    if isinstance(right, Decimal) or isinstance(left, Decimal):
        return Decimal(str(left)) == Decimal(str(right))
    return left == right


def _quote_by_key(conn: Connection, key: str) -> Any | None:
    return (
        conn.execute(
            text(
                """
                SELECT quote_id, quote_key, removed_at, changed_at, first_seen_at,
                       price_american, price_decimal, price_prob, payout_multiplier, is_main
                FROM odds.quote_current
                WHERE quote_key = :quote_key
                """
            ),
            {"quote_key": key},
        )
        .mappings()
        .first()
    )


def _newer_board_committed(
    engine: Engine | None,
    league: str,
    kind: str,
    book: str,
    scraped_at: datetime,
) -> bool:
    """True when a later scrape already committed, so this SET would move Redis backward."""
    if engine is None:
        return False
    try:
        with engine.connect() as conn:
            latest = conn.execute(
                text(
                    """
                    SELECT max(scraped_at) FROM odds.board_state
                    WHERE league = :league AND kind = :kind AND book = :book
                      AND completeness IN ('full', 'partial')
                    """
                ),
                {"league": league, "kind": kind, "book": book},
            ).scalar()
    except Exception:
        logger.exception("odds ingest could not recheck board order %s:%s:%s", league, kind, book)
        return False
    return latest is not None and latest > scraped_at


def _insert_quote(
    conn: Connection,
    quote: NormalizedQuote,
    scraped_at: datetime,
    *,
    removed_at: datetime | None,
) -> int:
    params = _quote_params(quote, scraped_at, removed_at=removed_at, changed=True)
    params["first_seen_at"] = scraped_at
    row = conn.execute(
        text(
            """
            INSERT INTO odds.quote_current (
                quote_key, league, kind, book, book_event_id, start_time,
                home_team, away_team, market_raw, period, subject_name, team,
                side, line, variant, is_main, pricing, price_american,
                price_decimal, price_prob, payout_multiplier, stake,
                line_updated_at, scraped_at, first_seen_at, changed_at, removed_at
            ) VALUES (
                :quote_key, :league, :kind, :book, :book_event_id, :start_time,
                :home_team, :away_team, :market_raw, :period, :subject_name, :team,
                :side, :line, :variant, :is_main, :pricing, :price_american,
                :price_decimal, :price_prob, :payout_multiplier, :stake,
                :line_updated_at, :scraped_at, :first_seen_at, :changed_at, :removed_at
            )
            RETURNING quote_id
            """
        ),
        params,
    ).scalar_one()
    return int(row)


def _update_quote(
    conn: Connection,
    quote: NormalizedQuote,
    scraped_at: datetime,
    *,
    removed_at: datetime | None,
    changed: bool,
) -> None:
    params = _quote_params(quote, scraped_at, removed_at=removed_at, changed=changed)
    # A descriptive edit (start time, stake) must not look like a price change.
    statements = {
        True: """
            UPDATE odds.quote_current SET
                book_event_id = :book_event_id,
                start_time = :start_time,
                home_team = :home_team,
                away_team = :away_team,
                market_raw = :market_raw,
                period = :period,
                subject_name = :subject_name,
                team = :team,
                side = :side,
                line = :line,
                variant = :variant,
                is_main = :is_main,
                pricing = :pricing,
                price_american = :price_american,
                price_decimal = :price_decimal,
                price_prob = :price_prob,
                payout_multiplier = :payout_multiplier,
                stake = :stake,
                line_updated_at = :line_updated_at,
                scraped_at = :scraped_at,
                changed_at = :changed_at,
                removed_at = :removed_at
            WHERE quote_key = :quote_key
        """,
        False: """
            UPDATE odds.quote_current SET
                book_event_id = :book_event_id,
                start_time = :start_time,
                home_team = :home_team,
                away_team = :away_team,
                market_raw = :market_raw,
                period = :period,
                subject_name = :subject_name,
                team = :team,
                side = :side,
                line = :line,
                variant = :variant,
                is_main = :is_main,
                pricing = :pricing,
                price_american = :price_american,
                price_decimal = :price_decimal,
                price_prob = :price_prob,
                payout_multiplier = :payout_multiplier,
                stake = :stake,
                line_updated_at = :line_updated_at,
                scraped_at = :scraped_at,
                removed_at = :removed_at
            WHERE quote_key = :quote_key
        """,
    }
    conn.execute(text(statements[changed]), params)


def _insert_history(
    conn: Connection,
    quote_id: int,
    quote: NormalizedQuote,
    scraped_at: datetime,
    run_id: str,
    change_type: str,
) -> None:
    conn.execute(
        text(
            """
            INSERT INTO odds.quote_history (
                quote_id, scraped_at, change_type, line, is_main,
                price_american, price_decimal, price_prob, payout_multiplier, run_id
            ) VALUES (
                :quote_id, :scraped_at, :change_type, :line, :is_main,
                :price_american, :price_decimal, :price_prob, :payout_multiplier, :run_id
            )
            """
        ),
        {
            "quote_id": quote_id,
            "scraped_at": scraped_at,
            "change_type": change_type,
            "line": quote.line,
            "is_main": quote.is_main,
            "price_american": quote.price_american,
            "price_decimal": quote.price_decimal,
            "price_prob": quote.price_prob,
            "payout_multiplier": quote.payout_multiplier,
            "run_id": run_id,
        },
    )


def _insert_history_removed(conn: Connection, current: Any, scraped_at: datetime, run_id: str) -> None:
    conn.execute(
        text(
            """
            INSERT INTO odds.quote_history (
                quote_id, scraped_at, change_type, line, is_main,
                price_american, price_decimal, price_prob, payout_multiplier, run_id
            )
            SELECT quote_id, :scraped_at, 'remove', line, is_main,
                   price_american, price_decimal, price_prob, payout_multiplier, :run_id
            FROM odds.quote_current
            WHERE quote_id = :quote_id
            """
        ),
        {"scraped_at": scraped_at, "run_id": run_id, "quote_id": current["quote_id"]},
    )


def _select_live(conn: Connection, league: str, kind: str, book: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(
            """
            SELECT * FROM odds.quote_current
            WHERE league = :league AND kind = :kind AND book = :book
              AND removed_at IS NULL
            ORDER BY quote_key
            """
        ),
        {"league": league, "kind": kind, "book": book},
    ).mappings()
    return [_row_payload(row) for row in rows]


def _insert_board_state(conn: Connection, **params: Any) -> None:
    conn.execute(
        text(
            """
            INSERT INTO odds.board_state (
                league, kind, book, scraped_at, run_id, completeness,
                n_quotes, n_opened, n_changed, n_removed, redis_ok, duration_ms
            ) VALUES (
                :league, :kind, :book, :scraped_at, :run_id, :completeness,
                :n_quotes, :opened, :changed, :removed, :redis_ok, :duration_ms
            )
            ON CONFLICT (league, kind, book, scraped_at) DO NOTHING
            """
        ),
        params,
    )


def _mark_redis(
    engine: Engine,
    league: str,
    kind: str,
    book: str,
    scraped_at: datetime,
    redis_ok: bool,
    duration_ms: int,
) -> None:
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    UPDATE odds.board_state
                    SET redis_ok = :redis_ok, duration_ms = :duration_ms
                    WHERE league = :league AND kind = :kind AND book = :book
                      AND scraped_at = :scraped_at
                    """
                ),
                {
                    "redis_ok": redis_ok,
                    "duration_ms": duration_ms,
                    "league": league,
                    "kind": kind,
                    "book": book,
                    "scraped_at": scraped_at,
                },
            )
    except Exception:
        logger.exception("odds ingest could not record redis_ok board=%s:%s:%s", league, kind, book)


def _write_redis(
    *,
    league: str,
    kind: str,
    book: str,
    quotes: list[NormalizedQuote],
    live_payload: list[dict[str, Any]] | None,
    scraped_at: datetime,
    run_id: str,
    completeness: str,
    history_ok: bool,
) -> bool:
    client = _redis_client()
    if client is None:
        return False
    prefix = os.environ.get("ODDS_REDIS_PREFIX", "odds:v1:")
    key = f"{prefix}board:{league}:{kind}:{book}"
    try:
        if live_payload is not None:
            stored = live_payload
        elif completeness == "partial":
            stored = _merge_redis(client, key, quotes)
        else:
            stored = [_quote_payload(quote, scraped_at) for quote in quotes]
        body = {
            "meta": {
                "scraped_at": scraped_at.isoformat(),
                "published_at": datetime.now(timezone.utc).isoformat(),
                "run_id": run_id,
                "n": len(stored),
                "completeness": completeness,
                "history_ok": history_ok,
            },
            "quotes": stored,
        }
        client.set(key, json.dumps(body), ex=_REDIS_TTL_SECONDS)
        client.sadd(f"{prefix}boards:{league}", f"{kind}:{book}")
        return True
    except Exception:
        logger.exception("odds ingest redis failed board=%s:%s:%s", league, kind, book)
        return False


def _merge_redis(client: Any, key: str, quotes: list[NormalizedQuote]) -> list[dict[str, Any]]:
    raw = client.get(key)
    current: list[dict[str, Any]] = []
    if raw:
        loaded = json.loads(raw)
        if isinstance(loaded, dict):
            current = list(loaded.get("quotes") or [])
    merged = {item["quote_key"]: item for item in current if item.get("quote_key")}
    for quote in quotes:
        merged[quote_key(quote)] = _quote_payload(quote, quote.scraped_at)
    return [merged[key] for key in sorted(merged)]


def _quote_params(
    quote: NormalizedQuote,
    scraped_at: datetime,
    *,
    removed_at: datetime | None,
    changed: bool,
) -> dict[str, Any]:
    return {
        "quote_key": quote_key(quote),
        "league": quote.league,
        "kind": quote.kind,
        "book": quote.book,
        "book_event_id": quote.book_event_id,
        "start_time": quote.start_time,
        "home_team": quote.home_team,
        "away_team": quote.away_team,
        "market_raw": quote.market_raw,
        "period": quote.period,
        "subject_name": quote.subject_name,
        "team": quote.team,
        "side": quote.side,
        "line": quote.line,
        "variant": quote.variant,
        "is_main": bool(quote.is_main),
        "pricing": quote.pricing,
        "price_american": quote.price_american,
        "price_decimal": quote.price_decimal,
        "price_prob": quote.price_prob,
        "payout_multiplier": quote.payout_multiplier,
        "stake": quote.stake,
        "line_updated_at": quote.line_updated_at,
        "scraped_at": scraped_at,
        "changed_at": scraped_at if changed else scraped_at,
        "removed_at": removed_at,
    }


def _quote_payload(quote: NormalizedQuote, scraped_at: datetime) -> dict[str, Any]:
    return {
        "quote_key": quote_key(quote),
        "league": quote.league,
        "kind": quote.kind,
        "book": quote.book,
        "book_event_id": quote.book_event_id,
        "start_time": _iso(quote.start_time),
        "home_team": quote.home_team,
        "away_team": quote.away_team,
        "market_raw": quote.market_raw,
        "period": quote.period,
        "subject_name": quote.subject_name,
        "team": quote.team,
        "side": quote.side,
        "line": _num(quote.line),
        "variant": quote.variant,
        "is_main": bool(quote.is_main),
        "pricing": quote.pricing,
        "price_american": quote.price_american,
        "price_decimal": _num(quote.price_decimal),
        "price_prob": _num(quote.price_prob),
        "payout_multiplier": _num(quote.payout_multiplier),
        "stake": _num(quote.stake),
        "line_updated_at": _iso(quote.line_updated_at),
        "scraped_at": scraped_at.isoformat(),
        "changed_at": scraped_at.isoformat(),
    }


def _row_payload(row: Any) -> dict[str, Any]:
    return {
        "quote_key": row["quote_key"],
        "league": row["league"],
        "kind": row["kind"],
        "book": row["book"],
        "book_event_id": row["book_event_id"],
        "start_time": _iso(row["start_time"]),
        "home_team": row["home_team"],
        "away_team": row["away_team"],
        "market_raw": row["market_raw"],
        "period": row["period"],
        "subject_name": row["subject_name"],
        "team": row["team"],
        "side": row["side"],
        "line": _num(row["line"]),
        "variant": row["variant"],
        "is_main": row["is_main"],
        "pricing": row["pricing"],
        "price_american": row["price_american"],
        "price_decimal": _num(row["price_decimal"]),
        "price_prob": _num(row["price_prob"]),
        "payout_multiplier": _num(row["payout_multiplier"]),
        "stake": _num(row["stake"]),
        "line_updated_at": _iso(row["line_updated_at"]),
        "scraped_at": _iso(row["scraped_at"]),
        "changed_at": _iso(row["changed_at"]),
    }


def _engine() -> Engine | None:
    try:
        from src.utils.db import get_engine, postgres_url

        if not postgres_url():
            return None
        return get_engine()
    except Exception:
        logger.exception("history_gap engine unavailable")
        return None


def _clear_redis_league(league: str, boards: set[tuple[str, str]]) -> None:
    client = _redis_client()
    if client is None:
        return
    prefix = os.environ.get("ODDS_REDIS_PREFIX", "odds:v1:")
    try:
        members = client.smembers(f"{prefix}boards:{league}") or set()
        for member in members:
            if isinstance(member, str) and ":" in member:
                kind, book = member.split(":", 1)
                boards.add((kind, book))
        for kind, book in boards:
            client.delete(f"{prefix}board:{league}:{kind}:{book}")
            client.srem(f"{prefix}boards:{league}", f"{kind}:{book}")
    except Exception:
        logger.exception("odds clear redis failed league=%s", league)


def _redis_client() -> Any | None:
    url = os.environ.get("REDIS_URL")
    if not url:
        return None
    import redis

    return redis.Redis.from_url(
        url,
        socket_timeout=0.5,
        socket_connect_timeout=0.5,
        decode_responses=True,
    )


def _retention_days() -> int:
    raw = os.environ.get("ODDS_HISTORY_RETENTION_DAYS", "365")
    try:
        days = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"ODDS_HISTORY_RETENTION_DAYS must be an integer, got {raw!r}") from exc
    if days < 1:
        raise RuntimeError("ODDS_HISTORY_RETENTION_DAYS must be >= 1")
    return days


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


def _num(value: Decimal | float | int | None) -> str | None:
    if value is None:
        return None
    return format(Decimal(str(value)), "f")


if __name__ == "__main__":
    raise SystemExit(main())
