"""Odds API against real Postgres and a local redis-server."""

from __future__ import annotations

import ast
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
_WHEN = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
_TOKEN = "test-token"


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
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = int(sock.getsockname()[1])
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


@pytest.fixture
def api_db(odds_db_url: str, monkeypatch: pytest.MonkeyPatch):
    from src.odds.store import init_schema
    from src.utils.db import get_engine

    init_schema(odds_db_url)
    monkeypatch.setenv("SUPABASE_DB_URL", odds_db_url)
    monkeypatch.setenv("ODDS_INGEST_ENABLED", "1")
    monkeypatch.setenv("ODDS_API_TOKEN", _TOKEN)
    get_engine.cache_clear()
    engine = create_engine(odds_db_url)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE odds.quote_history, odds.quote_current, odds.board_state"))
    yield engine
    get_engine.cache_clear()
    engine.dispose()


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
        "book_event_id": "event-a",
        "start_time": _WHEN + timedelta(hours=3),
    }
    fields.update(overrides)
    return NormalizedQuote(**fields)  # type: ignore[arg-type]


def _publish(quotes, *, book: str, scraped_at: datetime) -> None:
    from src.odds.ingest import publish

    result = publish("nba", book, quotes, scraped_at=scraped_at, kinds=("prop",))
    assert result is not None
    assert result[0].history_ok is True


def _get(app, path: str, **kwargs):
    import asyncio

    import httpx

    async def _request():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://odds") as client:
            response = await client.get(path, **kwargs)
            await response.aread()
            return response

    return asyncio.run(_request())


def _app(clock=None):
    from src.odds_api.app import create_app

    app = create_app()
    if clock is not None:
        app.state.clock = clock
    return app


def test_dotenv_token_is_required(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("ODDS_API_TOKEN=from-dotenv\n", encoding="utf-8")
    from src.odds_api.app import create_app
    from src.odds_api.settings import load_settings

    # Importing the app reads the repo .env. Drop that token and load only the file under test.
    monkeypatch.delenv("ODDS_API_TOKEN", raising=False)
    app = create_app(load_settings(env_file))
    denied = _get(app, "/v1/quotes", params={"league": "nba", "kind": "prop"})
    assert denied.status_code == 401
    allowed = _get(
        app,
        "/v1/quotes",
        params={"league": "nba", "kind": "prop"},
        headers={"Authorization": "Bearer from-dotenv"},
    )
    assert allowed.status_code != 401


def test_package_does_not_call_out_for_odds() -> None:
    root = Path(__file__).resolve().parents[4] / "src" / "odds_api"
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or "", *[alias.name for alias in node.names]]
            else:
                continue
            blob = " ".join(names).lower()
            assert "httpx" not in blob, path.name
            assert "requests" not in blob, path.name
            assert "parlay" not in blob, path.name
            assert "sharp" not in blob, path.name


def test_auth_filters_and_stale_flag(api_db, redis_server: _RedisServer) -> None:
    _publish([_quote()], book="draftkings", scraped_at=_WHEN)
    _publish(
        [
            _quote(
                book="fanduel",
                subject_name="Jalen Brunson",
                line=Decimal("28.5"),
                price_american=-120,
                is_main=False,
                book_event_id="event-b",
            )
        ],
        book="fanduel",
        scraped_at=_WHEN,
    )
    app = _app(lambda: _WHEN + timedelta(seconds=30))
    denied = _get(app, "/v1/quotes", params={"league": "nba", "kind": "prop"})
    assert denied.status_code == 401
    assert denied.json()["error"]["code"] == "unauthorized"
    headers = {"Authorization": f"Bearer {_TOKEN}"}
    bad = _get(app, "/v1/quotes", params={"league": "nope", "kind": "prop"}, headers=headers)
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "bad_param"
    listed = _get(app, "/v1/quotes", params={"league": "nba", "kind": "prop"}, headers=headers)
    assert listed.status_code == 200
    assert {row["book"] for row in listed.json()["quotes"]} == {"draftkings", "fanduel"}
    only_dk = _get(
        app,
        "/v1/quotes",
        params={"league": "nba", "kind": "prop", "books": "draftkings"},
        headers=headers,
    )
    assert [row["book"] for row in only_dk.json()["quotes"]] == ["draftkings"]
    mains = _get(
        app,
        "/v1/quotes",
        params={"league": "nba", "kind": "prop", "mains_only": "true"},
        headers=headers,
    )
    assert [row["book"] for row in mains.json()["quotes"]] == ["draftkings"]
    one_event = _get(
        app,
        "/v1/quotes",
        params={"league": "nba", "kind": "prop", "event_id": "event-b"},
        headers=headers,
    )
    assert [row["book_event_id"] for row in one_event.json()["quotes"]] == ["event-b"]

    stale_app = _app(lambda: _WHEN + timedelta(seconds=1000))
    headers = {"Authorization": f"Bearer {_TOKEN}"}
    kept = _get(stale_app, "/v1/quotes", params={"league": "nba", "kind": "prop"}, headers=headers)
    assert kept.json()["boards"][0]["stale"] is True
    assert kept.json()["quotes"]
    dropped = _get(
        stale_app,
        "/v1/quotes",
        params={"league": "nba", "kind": "prop", "include_stale": "false"},
        headers=headers,
    )
    assert dropped.json()["quotes"] == []


def test_slate_rolls_at_6am_et_and_started_games_drop(api_db, redis_server: _RedisServer) -> None:
    # 07:30 UTC on Dec 17 2026 is 02:30 EST, so the slate opened at 06:00 ET the day before.
    now = datetime(2026, 12, 17, 7, 30, tzinfo=timezone.utc)
    before_slate = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
    in_slate = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
    _publish(
        [_quote(book="pinnacle", subject_name="Old Line", line=Decimal("1"))],
        book="pinnacle",
        scraped_at=before_slate,
    )
    _publish(
        [
            _quote(start_time=now - timedelta(minutes=1), subject_name="Tipped"),
            _quote(start_time=now + timedelta(hours=2), subject_name="Later"),
        ],
        book="draftkings",
        scraped_at=in_slate,
    )
    app = _app(lambda: now)
    response = _get(
        app,
        "/v1/quotes",
        params={"league": "nba", "kind": "prop"},
        headers={"Authorization": f"Bearer {_TOKEN}"},
    )
    assert response.status_code == 200
    body = response.json()
    served = {row["book"]: row["served"] for row in body["boards"]}
    assert served["pinnacle"] is False
    assert served["draftkings"] is True
    assert [row["subject_name"] for row in body["quotes"]] == ["Later"]


def test_flushed_redis_is_served_from_postgres(api_db, redis_server: _RedisServer) -> None:
    import redis

    _publish([_quote()], book="draftkings", scraped_at=_WHEN)
    redis.Redis.from_url(redis_server.url).flushall()
    app = _app(lambda: _WHEN + timedelta(seconds=5))
    response = _get(
        app,
        "/v1/quotes",
        params={"league": "nba", "kind": "prop"},
        headers={"Authorization": f"Bearer {_TOKEN}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["degraded"] == []
    assert body["boards"][0]["store"] == "postgres"
    assert body["quotes"][0]["price_american"] == -110
    app.state.pg_store.members = lambda league: (_ for _ in ()).throw(RuntimeError("db down"))
    failed = _get(
        app,
        "/v1/quotes",
        params={"league": "nba", "kind": "prop"},
        headers={"Authorization": f"Bearer {_TOKEN}"},
    )
    assert failed.status_code == 503
    assert failed.json()["error"]["code"] == "store_unavailable"


def test_redis_down_is_degraded_and_both_down_is_503(
    api_db, redis_server: _RedisServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    _publish([_quote()], book="draftkings", scraped_at=_WHEN)
    redis_server.stop()
    app = _app(lambda: _WHEN + timedelta(seconds=5))
    health = _get(app, "/v1/health")
    quotes = _get(
        app,
        "/v1/quotes",
        params={"league": "nba", "kind": "prop"},
        headers={"Authorization": f"Bearer {_TOKEN}"},
    )
    assert health.status_code == 200
    assert health.json()["redis"] == "down"
    assert health.json()["postgres"] == "ok"
    assert quotes.status_code == 200
    assert quotes.json()["degraded"] == ["redis_unavailable"]
    assert quotes.json()["boards"][0]["store"] == "postgres"

    from src.utils.db import get_engine

    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://nope:nope@127.0.0.1:1/nope")
    get_engine.cache_clear()
    dead = _app(lambda: _WHEN)
    health = _get(dead, "/v1/health")
    quotes = _get(
        dead,
        "/v1/quotes",
        params={"league": "nba", "kind": "prop"},
        headers={"Authorization": f"Bearer {_TOKEN}"},
    )
    assert health.status_code == 503
    assert health.json()["postgres"] == "down"
    assert quotes.status_code == 503
    assert quotes.json()["error"]["code"] == "store_unavailable"
