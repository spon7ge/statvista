"""NBA player slugs keep hyphens, accents, apostrophes, and suffixes straight."""

from __future__ import annotations

import json
import time

import pytest
from fastapi import HTTPException, Response

from app.domains.betting import season_log_cache as cache
from app.domains.betting.season_log_index import clear_player_index_cache
from app.domains.nba.player_logs import get_player_logs
from app.domains.nba.player_slug import player_slug, resolve_player_key
from app.domains.nba.routes import nba_player_logs


SLUG_CASES = [
    ("Shai Gilgeous-Alexander", "shai-gilgeous-alexander"),
    ("Luka Dončić", "luka-doncic"),
    ("De'Aaron Fox", "deaaron-fox"),
    ("P.J. Washington", "pj-washington"),
    ("Jaren Jackson Jr.", "jaren-jackson-jr"),
]


@pytest.mark.parametrize(("name", "slug"), SLUG_CASES)
def test_player_slug_table(name: str, slug: str) -> None:
    assert player_slug(name) == slug


def test_resolve_exact_slug_then_lookup_variants() -> None:
    names = [
        "Shai Gilgeous-Alexander",
        "Jaren Jackson Jr.",
        "Matt Hibner",
        "Michael Carter",
        "Michael Carter II",
    ]
    assert resolve_player_key("shai-gilgeous-alexander", names) == "shai gilgeous-alexander"
    assert resolve_player_key("jaren-jackson-jr", names) == "jaren jackson jr."
    assert resolve_player_key("jaren-jackson", names) == "jaren jackson jr."
    assert resolve_player_key("matthew-hibner", names) == "matt hibner"
    assert resolve_player_key("michael-carter-ii", names) == "michael carter ii"
    assert resolve_player_key("michael-carter", names) == "michael carter"


def test_ambiguous_variant_is_no_match() -> None:
    names = ["Jaren Jackson Jr.", "Jaren Jackson Sr."]
    assert resolve_player_key("jaren-jackson", names) is None
    assert resolve_player_key("jaren-jackson-jr", names) == "jaren jackson jr."


def _write_player(directory, name: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": cache.CACHE_VERSION,
        "fetched_at": time.time(),
        "logs": {
            "player_base": [
                {
                    "PLAYER_NAME": name,
                    "TEAM_ABBREVIATION": "OKC",
                    "GAME_DATE": "2026-12-16",
                    "GAME_ID": "1",
                    "MATCHUP": "OKC vs. LAL",
                    "WL": "W",
                    "SEASON_TYPE": "Regular Season",
                    "MIN": 36,
                    "PTS": 30,
                    "REB": 5,
                    "AST": 6,
                    "STL": 1,
                    "BLK": 1,
                    "TOV": 2,
                    "FGM": 10,
                    "FGA": 20,
                    "FG3M": 2,
                    "FG3A": 6,
                    "FTM": 8,
                    "FTA": 8,
                    "PLUS_MINUS": 5,
                }
            ]
        },
    }
    (directory / "nba.json").write_text(json.dumps(payload))


@pytest.fixture
def shai_logs(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    clear_player_index_cache()
    _write_player(tmp_path, "Shai Gilgeous-Alexander")


@pytest.mark.asyncio
async def test_hyphenated_name_logs_round_trip(shai_logs, monkeypatch):
    async def empty_index():
        return {}

    monkeypatch.setattr(
        "app.domains.nba.player_slug.get_nba_player_index", empty_index
    )
    logs = await get_player_logs("shai-gilgeous-alexander", 20)
    assert logs.player_key == "shai gilgeous-alexander"
    assert logs.games[0].pts == 30


@pytest.mark.asyncio
async def test_hyphenated_logs_route(shai_logs, monkeypatch):
    async def empty_index():
        return {}

    monkeypatch.setattr(
        "app.domains.nba.player_slug.get_nba_player_index", empty_index
    )
    response = Response()
    logs = await nba_player_logs("shai-gilgeous-alexander", response, limit=20)
    assert logs.name == "Shai Gilgeous-Alexander"
    assert response.headers["Cache-Control"] == "private, max-age=300"


@pytest.mark.asyncio
async def test_unknown_hyphenated_slug_is_404(shai_logs, monkeypatch):
    async def empty_index():
        return {}

    monkeypatch.setattr(
        "app.domains.nba.player_slug.get_nba_player_index", empty_index
    )
    with pytest.raises(HTTPException) as exc:
        await nba_player_logs("nobody-here", Response(), limit=20)
    assert exc.value.status_code == 404
