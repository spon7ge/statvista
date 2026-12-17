"""odds store schema applies twice on a local Postgres."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import make_url

_ROOT = Path(__file__).resolve().parents[4]
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def test_local_db_compose_mounts_the_odds_store() -> None:
    text_body = (_ROOT / "docker-compose.local-db.yml").read_text(encoding="utf-8")
    assert "./src/odds/store:/docker-migrations" in text_body
    assert "db/migrations" not in text_body


def _docker_reachable() -> bool:
    try:
        import docker

        docker.from_env().ping()
        return True
    except Exception:
        return False


def _assert_local(url: str) -> None:
    host = (make_url(url).host or "").lower()
    if host not in _LOCAL_HOSTS:
        pytest.fail(f"Refusing non-local odds test database host: {host!r}")


def _configured_test_url() -> str | None:
    # Read the one test variable. Do not load the rest of .env into the process.
    if os.environ.get("ODDS_TEST_DB_URL"):
        return os.environ["ODDS_TEST_DB_URL"]
    return dotenv_values(_ROOT / ".env").get("ODDS_TEST_DB_URL") or None


@pytest.fixture(scope="module")
def odds_test_db_url() -> str:
    configured = _configured_test_url()
    if configured:
        _assert_local(configured)
        yield configured
        return
    if not _docker_reachable():
        pytest.skip("Docker is not running and ODDS_TEST_DB_URL is unset")
    from testcontainers.community.postgres import PostgresContainer

    with PostgresContainer("postgres:15-alpine") as postgres:
        url = postgres.get_connection_url()
        _assert_local(url)
        yield url


def test_init_applies_schema_twice(odds_test_db_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_DB_URL", odds_test_db_url)
    from src.odds.store.__main__ import main

    assert main(["init"]) == 0

    engine = create_engine(odds_test_db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO odds.quote_current (
                    quote_key, league, kind, book, market_raw, side,
                    is_main, pricing, scraped_at, first_seen_at, changed_at
                ) VALUES (
                    'nba|prop|draftkings|-|player_points|-|austin_reaves|over|24.5|-',
                    'nba', 'prop', 'draftkings', 'player_points', 'over',
                    true, 'american', now(), now(), now()
                )
                """
            )
        )
    assert main(["init"]) == 0

    with engine.connect() as conn:
        tables = {
            row[0]
            for row in conn.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'odds'"
                )
            )
        }
        indexes = {
            row[0]
            for row in conn.execute(
                text("SELECT indexname FROM pg_indexes WHERE schemaname = 'odds'")
            )
        }
        kept = conn.execute(
            text("SELECT quote_key FROM odds.quote_current")
        ).scalar_one()
        columns = {
            row[0]
            for row in conn.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = 'odds' AND table_name = 'quote_current'"
                )
            )
        }
        live_index = conn.execute(
            text(
                """
                SELECT pg_get_expr(i.indpred, i.indrelid)
                FROM pg_index i
                JOIN pg_class c ON c.oid = i.indexrelid
                WHERE c.relname = 'quote_current_live_board_idx'
                """
            )
        ).scalar_one()
        history_access = conn.execute(
            text(
                """
                SELECT a.amname
                FROM pg_class c
                JOIN pg_am a ON a.oid = c.relam
                WHERE c.relname = 'quote_history_scraped_at_brin'
                """
            )
        ).scalar_one()
    with pytest.raises(Exception):
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO odds.board_state (
                        league, kind, book, scraped_at, run_id, completeness,
                        n_quotes, n_opened, n_changed, n_removed, redis_ok, duration_ms
                    ) VALUES (
                        'nba', 'prop', 'draftkings', now(),
                        '00000000-0000-0000-0000-000000000000', 'nope',
                        0, 0, 0, 0, false, 0
                    )
                    """
                )
            )
    engine.dispose()
    assert tables == {"board_state", "quote_current", "quote_history"}
    assert kept == "nba|prop|draftkings|-|player_points|-|austin_reaves|over|24.5|-"
    assert {
        "quote_key",
        "book_event_id",
        "price_prob",
        "payout_multiplier",
        "stake",
        "removed_at",
    } <= columns
    assert "quote_current_live_board_idx" in indexes
    assert "removed_at IS NULL" in live_index
    assert history_access == "brin"
