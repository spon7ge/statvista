"""Player logs come from the nightly cache and round-trip a slug."""

from __future__ import annotations

import json
import time

import pytest
from fastapi import HTTPException, Response
from fastapi.testclient import TestClient

from app.domains.betting import season_log_cache as cache
from app.domains.betting.season_log_index import clear_player_index_cache
from app.domains.nba.player_logs import get_player_logs
from app.domains.nba.player_slug import player_slug
from app.domains.nba.routes import nba_player_logs
from app.main import app

client = TestClient(app)


def _write(directory, name: str, pts: int, when: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": cache.CACHE_VERSION,
        "fetched_at": time.time(),
        "logs": {
            "player_base": [
                {
                    "PLAYER_NAME": name,
                    "TEAM_ABBREVIATION": "DAL",
                    "GAME_DATE": when,
                    "GAME_ID": when,
                    "MATCHUP": "DAL vs. LAL",
                    "WL": "W",
                    "SEASON_TYPE": "Regular Season",
                    "MIN": 36,
                    "PTS": pts,
                    "REB": 8,
                    "AST": 9,
                    "STL": 1,
                    "BLK": 0,
                    "TOV": 3,
                    "FGM": 10,
                    "FGA": 20,
                    "FG3M": 4,
                    "FG3A": 10,
                    "FTM": 6,
                    "FTA": 6,
                    "PLUS_MINUS": 5,
                }
            ]
        },
    }
    (directory / "nba.json").write_text(json.dumps(payload))


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    clear_player_index_cache()
    _write(tmp_path, "Luka Doncic", 33, "2026-12-16")


@pytest.mark.asyncio
async def test_slug_round_trip(tmp_path, monkeypatch):
    async def empty_index():
        return {}

    monkeypatch.setattr(
        "app.domains.nba.player_slug.get_nba_player_index", empty_index
    )
    assert player_slug("Luka Doncic") == "luka-doncic"
    logs = await get_player_logs("luka-doncic", 20)
    assert logs.player_key == "luka doncic"
    assert logs.games[0].pts == 33
    assert logs.games[0].opp == "LAL"
    assert logs.games[0].home_away == "home"


@pytest.mark.asyncio
async def test_unknown_player_is_404(monkeypatch):
    async def empty_index():
        return {}

    monkeypatch.setattr(
        "app.domains.nba.player_slug.get_nba_player_index", empty_index
    )
    with pytest.raises(HTTPException) as exc:
        await nba_player_logs("nobody-here", Response(), limit=20)
    assert exc.value.status_code == 404


def test_limit_is_bounded():
    low = client.get("/api/nba/players/luka-doncic/logs?limit=0")
    high = client.get("/api/nba/players/luka-doncic/logs?limit=83")
    assert low.status_code == 422
    assert high.status_code == 422
