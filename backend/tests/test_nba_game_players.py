"""GET /api/nba/games/{id}/players reads the roster and the nightly logs."""

from __future__ import annotations

import json
import time
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException, Response

from app.domains.betting import season_log_cache as cache
from app.domains.betting.season_log_index import clear_player_index_cache
from app.domains.nba.game_players import get_nba_game_players
from app.domains.nba.routes import nba_game_players
from app.domains.nba.schemas_game_detail import GameDetailTeam, NbaGameDetail


def _detail() -> NbaGameDetail:
    return NbaGameDetail(
        espn_event_id="401810001",
        status="scheduled",
        status_label="7:00 PM ET",
        venue=None,
        game_date="2026-12-17",
        away=GameDetailTeam(
            id="6", abbrev="DAL", name="Dallas Mavericks", score=None, color="#000"
        ),
        home=GameDetailTeam(
            id="13", abbrev="LAL", name="Los Angeles Lakers", score=None, color="#111"
        ),
        fg_made=0,
        fg_attempted=0,
        latest_play=None,
        shots=[],
        plays=[],
        win_probability=None,
        matchup_prediction=None,
        projected_starters=None,
        season_leaders=None,
        injuries=None,
        box_score=None,
        fetched_at="2026-12-17T00:00:00Z",
    )


def _roster() -> dict:
    return {
        "athletes": [
            {
                "id": "1",
                "displayName": "Luka Doncic",
                "lastName": "Doncic",
                "jersey": "77",
                "position": {"abbreviation": "G"},
            },
            {
                "id": "2",
                "displayName": "Unmatched Rookie",
                "lastName": "Rookie",
                "jersey": "0",
                "position": {"abbreviation": "F"},
            },
        ]
    }


def _write_logs(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    row = {
        "PLAYER_NAME": "Luka Doncic",
        "TEAM_ABBREVIATION": "DAL",
        "GAME_DATE": "2026-12-16",
        "GAME_ID": "g1",
        "MATCHUP": "DAL vs. LAL",
        "WL": "W",
        "SEASON_TYPE": "Regular Season",
        "MIN": 36,
        "PTS": 30,
        "REB": 8,
        "AST": 9,
        "STL": 1,
        "BLK": 0,
        "TOV": 3,
        "FG3M": 4,
        "FG3A": 10,
        "FGM": 10,
        "FGA": 20,
        "FTM": 6,
        "FTA": 6,
    }
    other = {
        **row,
        "TEAM_ABBREVIATION": "LAL",
        "MATCHUP": "LAL @ DAL",
        "WL": "L",
        "PTS": 100,
        "REB": 40,
        "AST": 20,
        "FG3M": 12,
    }
    payload = {
        "version": cache.CACHE_VERSION,
        "fetched_at": time.time(),
        "logs": {
            "player_base": [row],
            "team_base": [row, other],
        },
    }
    (directory / "nba.json").write_text(json.dumps(payload))


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    clear_player_index_cache()
    monkeypatch.setattr(
        "app.domains.nba.game_players.get_game_detail",
        _async(_detail()),
    )
    monkeypatch.setattr(
        "app.domains.nba.game_players.fetch_espn_roster",
        _async(_roster()),
    )
    monkeypatch.setattr(
        "app.domains.nba.game_players.load_player_ranks",
        lambda league: {"luka doncic": {"gp": 10, "pts": "32.5", "reb": "8.0", "ast": "9.0"}},
    )


def _async(value):
    async def inner(*_args, **_kwargs):
        return value

    return inner


@pytest.mark.asyncio
async def test_unknown_event_is_404():
    with pytest.raises(HTTPException) as exc:
        await nba_game_players("not-an-id", Response())
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_players_include_log_windows_and_cache_header(tmp_path):
    _write_logs(tmp_path)
    response = Response()
    body_model = await nba_game_players("401810001", response)
    assert response.headers["cache-control"] == "private, max-age=300"
    body = body_model.model_dump()
    luka = body["away"]["players"][0]
    assert luka["player_key"] == "luka doncic"
    assert luka["season"]["pts"] == 32.5
    assert luka["season"]["fg3m"] == 4.0
    assert luka["l5"]["pts"] == 30.0
    assert luka["l5"]["pra"] == 47.0
    assert luka["last_game"]["opp"] == "LAL"
    assert "unmatched_players:2" in body["warnings"]
    assert body["away"]["team"]["allowed"]["pts"] == 100.0
    assert body["away"]["team"]["allowed"]["pts_rank"] == 2


@pytest.mark.asyncio
async def test_missing_log_file_is_200_with_a_warning():
    body = await nba_game_players("401810001", Response())
    assert "season_logs_missing" in body.warnings


@pytest.mark.asyncio
async def test_players_tab_leaders_use_profile_headshot_url(tmp_path):
    _write_logs(tmp_path)
    body = await get_nba_game_players("401810001")
    leaders = body.away.leaders
    assert leaders
    assert all(
        card.headshot_url
        == f"https://a.espncdn.com/i/headshots/nba/players/full/{card.player_id}.png"
        for card in leaders
    )


@pytest.mark.asyncio
async def test_players_do_not_call_stats_or_espn_core(monkeypatch):
    calls: list[str] = []

    class Client:
        def __init__(self, *_args, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, url, *_args, **_kwargs):
            calls.append(str(url))
            raise AssertionError(url)

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    await get_nba_game_players("401810001")
    assert calls == []
    assert not any("stats.nba.com" in url or "sports.core.api.espn.com" in url for url in calls)
