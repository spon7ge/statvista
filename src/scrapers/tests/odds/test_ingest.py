"""Ingest against real Postgres and, when installed, a local redis-server."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import make_url

from src.odds.normalize.schema import NormalizedQuote

_ROOT = Path(__file__).resolve().parents[4]
_WHEN = datetime(2026, 6, 1, 18, 0, tzinfo=timezone.utc)


def _docker_reachable() -> bool:
    try:
        import docker

        docker.from_env().ping()
        return True
    except Exception:
        return False


def _local(url: str) -> None:
    host = (make_url(url).host or "").lower()
    if host not in {"localhost", "127.0.0.1", "::1"}:
        pytest.fail(f"Refusing non-local odds test database host: {host!r}")


@pytest.fixture(scope="module")
def odds_db_url() -> str:
    configured = os.environ.get("ODDS_TEST_DB_URL") or dotenv_values(_ROOT / ".env").get(
        "ODDS_TEST_DB_URL"
    )
    if configured:
        _local(configured)
        yield configured
        return
    if not _docker_reachable():
        pytest.skip("Docker is not running and ODDS_TEST_DB_URL is unset")
    from testcontainers.community.postgres import PostgresContainer

    with PostgresContainer("postgres:15-alpine") as postgres:
        url = postgres.get_connection_url()
        _local(url)
        yield url


@pytest.fixture
def ingest_db(odds_db_url: str, monkeypatch: pytest.MonkeyPatch):
    from src.odds.store import init_schema
    from src.utils.db import get_engine

    init_schema(odds_db_url)
    monkeypatch.setenv("DATABASE_URL", odds_db_url)
    monkeypatch.setenv("ODDS_INGEST_ENABLED", "1")
    monkeypatch.delenv("REDIS_URL", raising=False)
    get_engine.cache_clear()
    engine = create_engine(odds_db_url)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE odds.quote_history, odds.quote_current, odds.board_state"))
    yield engine
    get_engine.cache_clear()
    engine.dispose()


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class _RedisServer:
    def __init__(self, url: str, proc: subprocess.Popen[bytes]) -> None:
        self.url = url
        self.proc = proc

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()


@pytest.fixture
def redis_server(monkeypatch: pytest.MonkeyPatch) -> _RedisServer:
    binary = shutil.which("redis-server")
    if binary is None:
        pytest.skip("redis-server is not installed")
    port = _free_port()
    proc = subprocess.Popen(
        [binary, "--port", str(port), "--bind", "127.0.0.1", "--save", "", "--appendonly", "no"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"redis://127.0.0.1:{port}/0"
    deadline = time.time() + 5
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            if proc.poll() is not None:
                pytest.fail("redis-server exited")
            time.sleep(0.05)
    else:
        proc.kill()
        pytest.fail("redis-server did not accept connections")
    monkeypatch.setenv("REDIS_URL", url)
    server = _RedisServer(url, proc)
    yield server
    server.stop()


def _quote(**overrides: object) -> NormalizedQuote:
    fields: dict[str, object] = {
        "league": "nba",
        "kind": "prop",
        "book": "draftkings",
        "market_raw": "player_points",
        "side": "over",
        "pricing": "american",
        "scraped_at": _WHEN,
        "subject_name": "Austin Reaves",
        "line": Decimal("24.5"),
        "price_american": -110,
        "is_main": True,
    }
    fields.update(overrides)
    return NormalizedQuote(**fields)  # type: ignore[arg-type]


def _history(engine) -> list[tuple]:
    with engine.connect() as conn:
        return list(
            conn.execute(
                text(
                    """
                    SELECT change_type, price_american
                    FROM odds.quote_history
                    ORDER BY scraped_at, change_type
                    """
                )
            )
        )


def _publish(quotes, *, scraped_at, completeness="full"):
    from src.odds.ingest import publish

    return publish(
        "nba",
        "draftkings",
        quotes,
        scraped_at=scraped_at,
        completeness=completeness,
        kinds=("prop",),
    )


def test_open_change_remove_reopen_history(ingest_db) -> None:
    first = _quote()
    _publish([first], scraped_at=_WHEN)
    _publish([_quote(price_american=-120)], scraped_at=_WHEN + timedelta(minutes=1))
    # A full board that omits the quote removes it. An empty list does not.
    _publish(
        [_quote(subject_name="Replacement", line=Decimal("1"), price_american=-101)],
        scraped_at=_WHEN + timedelta(minutes=2),
    )
    _publish(
        [
            _quote(price_american=-120),
            _quote(subject_name="Replacement", line=Decimal("1"), price_american=-101),
        ],
        scraped_at=_WHEN + timedelta(minutes=3),
    )
    assert _history(ingest_db) == [
        ("open", -110),
        ("change", -120),
        ("open", -101),
        ("remove", -120),
        ("reopen", -120),
    ]


def test_unchanged_rerun_writes_no_history(ingest_db) -> None:
    _publish([_quote()], scraped_at=_WHEN)
    _publish([_quote(stake=Decimal("10"))], scraped_at=_WHEN + timedelta(minutes=1))
    assert _history(ingest_db) == [("open", -110)]


def test_reopen_outside_the_lookback_keeps_the_board(ingest_db) -> None:
    _publish([_quote()], scraped_at=_WHEN)
    _publish(
        [_quote(subject_name="Replacement", line=Decimal("1"), price_american=-101)],
        scraped_at=_WHEN + timedelta(minutes=1),
    )
    with ingest_db.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE odds.quote_current
                SET removed_at = :old
                WHERE subject_name = 'Austin Reaves'
                """
            ),
            {"old": _WHEN - timedelta(days=3)},
        )
    result = _publish([_quote(price_american=-120)], scraped_at=_WHEN + timedelta(minutes=2))
    assert result is not None
    assert result[0].history_ok is True
    assert ("reopen", -120) in _history(ingest_db)
    with ingest_db.connect() as conn:
        live = conn.execute(
            text(
                """
                SELECT price_american FROM odds.quote_current
                WHERE subject_name = 'Austin Reaves' AND removed_at IS NULL
                """
            )
        ).scalar_one()
    assert live == -120


def test_partial_does_not_remove_and_empty_does_not_replace(
    ingest_db, redis_server: _RedisServer
) -> None:
    other = _quote(subject_name="Jalen Brunson", line=Decimal("28.5"))
    _publish([_quote(), other], scraped_at=_WHEN)
    _publish([_quote(price_american=-115)], scraped_at=_WHEN + timedelta(minutes=1), completeness="partial")
    _publish([], scraped_at=_WHEN + timedelta(minutes=2))
    with ingest_db.connect() as conn:
        live = conn.execute(
            text("SELECT count(*) FROM odds.quote_current WHERE removed_at IS NULL")
        ).scalar_one()
        kinds = {
            row[0]
            for row in conn.execute(
                text("SELECT completeness FROM odds.board_state ORDER BY scraped_at")
            )
        }
    assert live == 2
    assert "empty" in kinds
    assert ("remove", -110) not in _history(ingest_db)
    import redis

    client = redis.Redis.from_url(redis_server.url, decode_responses=True)
    raw = client.get("odds:v1:board:nba:prop:draftkings")
    assert raw is not None
    body = json.loads(raw)
    assert len(body["quotes"]) == 2
    ttl = client.ttl("odds:v1:board:nba:prop:draftkings")
    assert 86000 <= ttl <= 86400
    assert client.sismember("odds:v1:boards:nba", "prop:draftkings")
    monkey_empty = client.get("odds:v1:board:nba:prop:draftkings")
    assert monkey_empty == raw


def test_clear_league_removes_live_quotes(ingest_db, redis_server: _RedisServer) -> None:
    from src.odds.ingest import clear_league

    _publish([_quote()], scraped_at=_WHEN)
    assert clear_league("nba", scraped_at=_WHEN + timedelta(minutes=1))
    with ingest_db.connect() as conn:
        live = conn.execute(
            text("SELECT count(*) FROM odds.quote_current WHERE removed_at IS NULL")
        ).scalar_one()
    assert live == 0
    import redis

    client = redis.Redis.from_url(redis_server.url, decode_responses=True)
    assert client.get("odds:v1:board:nba:prop:draftkings") is None
    assert not client.sismember("odds:v1:boards:nba", "prop:draftkings")


def test_out_of_order_run_is_rejected(ingest_db) -> None:
    _publish([_quote()], scraped_at=_WHEN)
    result = _publish([_quote(price_american=-200)], scraped_at=_WHEN - timedelta(hours=1))
    assert result is not None
    assert result[0].completeness == "rejected"
    with ingest_db.connect() as conn:
        price = conn.execute(
            text("SELECT price_american FROM odds.quote_current")
        ).scalar_one()
        rejected = conn.execute(
            text("SELECT count(*) FROM odds.board_state WHERE completeness = 'rejected'")
        ).scalar_one()
    assert price == -110
    assert rejected == 1


def test_maintain_deletes_only_old_history(ingest_db, monkeypatch: pytest.MonkeyPatch) -> None:
    _publish([_quote()], scraped_at=_WHEN)
    with ingest_db.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE odds.quote_history
                SET scraped_at = :old
                WHERE change_type = 'open'
                """
            ),
            {"old": datetime.now(timezone.utc) - timedelta(days=400)},
        )
        conn.execute(
            text(
                """
                INSERT INTO odds.quote_history (
                    quote_id, scraped_at, change_type, line, is_main,
                    price_american, price_decimal, price_prob, payout_multiplier, run_id
                )
                SELECT quote_id, now(), 'change', line, is_main,
                       -105, price_decimal, price_prob, payout_multiplier, run_id
                FROM odds.quote_history
                """
            )
        )
    monkeypatch.setenv("ODDS_HISTORY_RETENTION_DAYS", "365")
    from src.odds.ingest import maintain

    deleted = maintain()
    assert deleted == 1
    assert [row[0] for row in _history(ingest_db)] == ["change"]


def test_redis_failure_is_recorded_and_the_next_run_heals(ingest_db, redis_server: _RedisServer) -> None:
    import redis

    client = redis.Redis.from_url(redis_server.url, decode_responses=True)
    _publish([_quote()], scraped_at=_WHEN)
    assert client.get("odds:v1:board:nba:prop:draftkings")
    client.connection_pool.disconnect()
    redis_server.stop()
    later = _publish([_quote(price_american=-120)], scraped_at=_WHEN + timedelta(minutes=1))
    assert later is not None
    assert later[0].redis_ok is False
    with ingest_db.connect() as conn:
        flag = conn.execute(
            text(
                """
                SELECT redis_ok FROM odds.board_state
                WHERE scraped_at = :scraped_at
                """
            ),
            {"scraped_at": _WHEN + timedelta(minutes=1)},
        ).scalar_one()
    assert flag is False
    binary = shutil.which("redis-server")
    assert binary is not None
    port = int(redis_server.url.rsplit(":", 1)[-1].split("/")[0])
    revived = subprocess.Popen(
        [binary, "--port", str(port), "--bind", "127.0.0.1", "--save", "", "--appendonly", "no"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.time() + 5
        while time.time() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    break
            except OSError:
                time.sleep(0.05)
        else:
            pytest.fail("redis-server did not restart")
        healed = _publish([_quote(price_american=-120)], scraped_at=_WHEN + timedelta(minutes=2))
        assert healed is not None
        assert healed[0].redis_ok is True
        restored = redis.Redis.from_url(redis_server.url, decode_responses=True)
        body = json.loads(restored.get("odds:v1:board:nba:prop:draftkings"))
        assert body["meta"]["history_ok"] is True
        assert body["quotes"][0]["price_american"] == -120
    finally:
        if revived.poll() is None:
            revived.terminate()
            revived.wait(timeout=3)


def test_postgres_down_still_publishes_redis(
    monkeypatch: pytest.MonkeyPatch, redis_server: _RedisServer
) -> None:
    import redis

    monkeypatch.setenv("ODDS_INGEST_ENABLED", "1")
    monkeypatch.setattr("src.odds.ingest._engine", lambda: None)
    from src.odds.ingest import publish

    result = publish(
        "nba",
        "draftkings",
        [_quote()],
        scraped_at=_WHEN,
        kinds=("prop",),
    )
    assert result is not None
    assert result[0].history_ok is False
    assert result[0].redis_ok is True
    body = json.loads(
        redis.Redis.from_url(redis_server.url, decode_responses=True).get(
            "odds:v1:board:nba:prop:draftkings"
        )
    )
    assert body["meta"]["history_ok"] is False


def test_empty_publish_with_postgres_down_leaves_redis(
    ingest_db, redis_server: _RedisServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    import redis

    _publish([_quote()], scraped_at=_WHEN)
    client = redis.Redis.from_url(redis_server.url, decode_responses=True)
    before = client.get("odds:v1:board:nba:prop:draftkings")
    monkeypatch.setattr("src.odds.ingest._engine", lambda: None)
    from src.odds.ingest import publish

    result = publish(
        "nba",
        "draftkings",
        [],
        scraped_at=_WHEN + timedelta(minutes=1),
        kinds=("prop",),
    )
    assert result is not None
    assert result[0].completeness == "empty"
    assert result[0].redis_ok is False
    assert client.get("odds:v1:board:nba:prop:draftkings") == before


def test_snapshot_writers_publish_their_boards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple] = []

    def record(*args, **kwargs):
        calls.append((args[1], kwargs.get("kinds")))

    monkeypatch.setenv("ODDS_INGEST_ENABLED", "1")
    monkeypatch.setattr("src.odds.ingest.publish", record)
    from src.odds.ingest import publish_bovada_snapshots
    from src.scrapers.nba.nba_bovada import BovadaScraper
    from src.scrapers.nba.nba_kalshi import write_snapshots
    from src.scrapers.nba.nba_underdog import save_picks
    from src.scrapers.prizepicks_team_lines import write_projections_and_team

    write_snapshots([], [], props_path=str(tmp_path / "kalshi.json"), league="nba")
    from src.scrapers.nba.nba_polymarket import save as save_polymarket

    save_polymarket(
        [
            {
                "game_start_et": "2026-12-21 19:00",
                "game": "Suns vs Timberwolves",
                "market_type": "player_prop",
                "player": "Devin Booker",
                "stat": "Points",
                "outcome": "Yes",
                "line": 29.5,
                "american_odds": "+120",
                "ask": 0.45,
                "implied_prob": 0.45,
            }
        ],
        str(tmp_path / "polymarket"),
    )
    BovadaScraper(output_dir=str(tmp_path / "bovada")).write_snapshots(
        [],
        {"league": "nba", "fetched_at": "2026-06-01T18:00:00+00:00"},
    )
    write_projections_and_team(
        str(tmp_path / "pp.json"),
        {"league": "wnba", "fetched_at": "2026-06-01T18:00:00+00:00", "source": "prizepicks"},
        [],
    )
    save_picks([], str(tmp_path / "ud.json"), [])
    assert calls == [
        ("kalshi", ("prop", "game")),
        ("polymarket", ("prop", "game")),
        ("bovada", ("prop", "game")),
        ("prizepicks", ("game",)),
        ("underdog", ("game",)),
    ]


def test_loaders_publish_when_legacy_writes_are_off(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple] = []

    def record(*args, **kwargs):
        calls.append(kwargs.get("kinds"))
        if args and args[0] == "boom":
            raise RuntimeError("ingest down")

    monkeypatch.delenv("ODDS_WRITE_DB", raising=False)
    monkeypatch.setattr("src.odds.ingest.publish", record)
    from src.odds.load_snapshots import (
        load_draftkings_snapshot,
        load_fanduel_snapshot,
        load_novig_props_snapshot,
        load_novig_team_snapshot,
        load_pinnacle_props_snapshot,
        load_pinnacle_team_snapshot,
        load_prizepicks_snapshot,
        load_prophetx_props_snapshot,
        load_prophetx_team_snapshot,
        load_underdog_snapshot,
    )

    when = _WHEN
    assert load_prizepicks_snapshot([], league="nba", scraped_at=when) == 0
    assert load_underdog_snapshot([], league="nba", scraped_at=when) == 0
    assert load_draftkings_snapshot([], league="nfl", scraped_at=when) == 0
    assert load_fanduel_snapshot([], league="nfl", scraped_at=when) == 0
    assert load_pinnacle_props_snapshot([], league="nba", scraped_at=when) == 0
    assert load_pinnacle_team_snapshot([], league="nba", scraped_at=when) == 0
    assert load_prophetx_props_snapshot([], league="nba", scraped_at=when) == 0
    assert load_prophetx_team_snapshot([], league="nba", scraped_at=when) == 0
    assert load_novig_props_snapshot([], league="nba", scraped_at=when) == 0
    assert load_novig_team_snapshot([], league="nba", scraped_at=when) == 0
    assert calls == [("prop",)] * 5 + [
        ("game",),
        ("prop",),
        ("game",),
        ("prop",),
        ("game",),
    ]
    assert load_prizepicks_snapshot([], league="boom", scraped_at=when) == 0
