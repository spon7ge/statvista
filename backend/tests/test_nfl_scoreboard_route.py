from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.domains.nfl import scoreboard as svc
from app.domains.nfl.schemas_scoreboard import NflScoreboardDatesResponse

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def clear_cache():
    svc._cache.clear()
    svc._date_cache.clear()
    svc._dates_cache.clear()
    yield
    svc._cache.clear()
    svc._date_cache.clear()
    svc._dates_cache.clear()


def test_scoreboard_today_returns_no_store_and_nfl_games():
    espn = json.loads((FIXTURES / "espn_nfl_scoreboard.json").read_text())

    async def fake_fetch(date_et: str):
        return espn

    with patch.object(svc, "fetch_espn_scoreboard", side_effect=fake_fetch):
        client = TestClient(app)
        res = client.get("/api/nfl/scoreboard/today")
    assert res.status_code == 200
    assert res.headers.get("cache-control") == "no-store"
    body = res.json()
    assert body["date"]
    assert body["games"][0]["league"] == "nfl"


def test_scoreboard_by_date_returns_requested_date():
    espn = json.loads((FIXTURES / "espn_nfl_scoreboard.json").read_text())

    async def fake_fetch(date_et: str):
        return espn

    with patch.object(svc, "fetch_espn_scoreboard", side_effect=fake_fetch):
        client = TestClient(app)
        res = client.get("/api/nfl/scoreboard?date=2026-12-20")
    assert res.status_code == 200
    assert res.headers.get("cache-control") == "no-store"
    assert res.json()["date"] == "2026-12-20"


def test_scoreboard_by_date_rejects_bad_date():
    client = TestClient(app)
    res = client.get("/api/nfl/scoreboard?date=not-a-date")
    assert res.status_code == 422


def test_scoreboard_dates_returns_game_days():
    async def fake_dates():
        return NflScoreboardDatesResponse(
            dates=["2026-12-19", "2026-12-20"],
            fetched_at="2026-12-20T12:00:00-05:00",
        )

    with patch.object(svc, "get_scoreboard_dates", side_effect=fake_dates):
        client = TestClient(app)
        res = client.get("/api/nfl/scoreboard/dates")
    assert res.status_code == 200
    assert res.headers.get("cache-control") == "no-store"
    assert res.json()["dates"] == ["2026-12-19", "2026-12-20"]


def test_scoreboard_today_502_when_upstream_fails_with_empty_cache():
    async def boom(date_et: str):
        raise RuntimeError("upstream down")

    with patch.object(svc, "fetch_espn_scoreboard", side_effect=boom):
        client = TestClient(app)
        res = client.get("/api/nfl/scoreboard/today")
    assert res.status_code == 502
    assert res.headers.get("cache-control") == "no-store"


def test_scoreboard_by_date_502_when_upstream_fails_with_empty_cache():
    async def boom(date_et: str):
        raise RuntimeError("upstream down")

    with patch.object(svc, "fetch_espn_scoreboard", side_effect=boom):
        client = TestClient(app)
        res = client.get("/api/nfl/scoreboard?date=2026-12-20")
    assert res.status_code == 502
    assert res.headers.get("cache-control") == "no-store"


def test_scoreboard_dates_502_when_upstream_fails_with_empty_cache():
    async def boom():
        raise RuntimeError("upstream down")

    with patch.object(svc, "get_scoreboard_dates", side_effect=boom):
        client = TestClient(app)
        res = client.get("/api/nfl/scoreboard/dates")
    assert res.status_code == 502
    assert res.headers.get("cache-control") == "no-store"
