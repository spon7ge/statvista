from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.domains.mlb import odds as mlb_svc
from app.domains.mlb.schemas import MlbOddsGame, MlbOddsResponse


@pytest.fixture(autouse=True)
def clear_caches():
    mlb_svc._cache.clear()
    yield
    mlb_svc._cache.clear()


@pytest.fixture
def client():
    return TestClient(app)


def test_mlb_odds_today_ok(client):
    sample = MlbOddsResponse(
        as_of="2026-08-02T12:00:00Z",
        games=[
            MlbOddsGame(
                home_abbrev="BOS",
                away_abbrev="NYY",
                spread_team_abbrev="NYY",
                spread_line=-1.5,
                total=8.5,
                game_date="2026-08-02",
                sportsbook="draftkings",
            )
        ],
    )
    with patch(
        "app.domains.mlb.routes.get_today_odds",
        new=AsyncMock(return_value=sample),
    ):
        res = client.get("/api/mlb/odds/today")
    assert res.status_code == 200
    assert res.headers.get("cache-control") == "no-store"
    body = res.json()
    assert body["games"][0]["away_abbrev"] == "NYY"
    assert body["games"][0]["total"] == 8.5
