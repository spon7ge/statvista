"""Pregame fields on GET /api/nfl/games/{espn_event_id}."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.domains.nfl.game_detail import (
    clear_game_detail_cache,
    normalize_espn_summary,
)
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
client = TestClient(app)


def setup_function() -> None:
    clear_game_detail_cache()


def _payload() -> dict:
    return json.loads((FIXTURES / "espn_nfl_summary_scheduled.json").read_text())


def _detail(payload: dict | None = None):
    return normalize_espn_summary(
        payload or _payload(),
        espn_event_id="401873140",
        fetched_at="2026-12-22T13:00:00-08:00",
    )


def test_scheduled_summary_maps_alternate_team_colors() -> None:
    detail = _detail()
    assert detail.away.color == "#021018"
    assert detail.home.color == "#06424d"
    assert detail.away.alternate_color == "#eb0028"
    assert detail.home.alternate_color == "#000000"


def test_scheduled_summary_maps_records_last_five_and_prediction() -> None:
    detail = _detail()

    assert detail.status == "scheduled"
    assert detail.away.abbrev == "HOU"
    assert detail.home.abbrev == "PHI"
    assert detail.away.record == "5-9"
    assert detail.home.record == "4-10"
    assert detail.away.last_5 == "2-3"
    assert detail.home.last_5 == "2-3"
    assert detail.matchup_prediction is not None
    assert detail.matchup_prediction.away_win_pct == 74
    assert detail.matchup_prediction.home_win_pct == 26
    assert detail.matchup_prediction.source_label == "ESPN game projection"


def test_scheduled_summary_maps_game_leaders_injuries_and_season_team_stats() -> None:
    detail = _detail()

    assert detail.game_leaders is not None
    keys = [card.key for card in detail.game_leaders.leaders]
    assert keys == ["pass_yds", "rush_yds", "rec_yds"]
    passing = detail.game_leaders.leaders[0]
    assert passing.label == "PASS"
    assert passing.last_name == "Stroud"
    assert passing.name == "C.J. Stroud"
    assert passing.team_abbrev == "HOU"
    assert passing.side == "away"
    assert passing.value == "3729"
    rushing = detail.game_leaders.leaders[1]
    assert rushing.last_name == "Barkley"
    assert rushing.side == "home"
    receiving = detail.game_leaders.leaders[2]
    assert receiving.last_name == "Collins"
    assert detail.season_team_stats.home.pts == 18.6

    assert detail.injuries is not None
    assert detail.injuries.away[0].name == "Dylan Horton"
    assert detail.injuries.home[0].name == "Riq Woolen"
    assert detail.injuries.home[0].position == "CB"
    assert detail.injuries.home[0].status == "Questionable"

    assert detail.season_team_stats is not None
    assert detail.season_team_stats.away.pts == 23.1
    assert detail.season_team_stats.away.ypg == 352.9
    assert detail.season_team_stats.away.pass_ypg == 267.6
    assert detail.season_team_stats.away.rush_ypg == 85.3


def test_live_summary_leaves_pregame_fields_empty() -> None:
    payload = json.loads((FIXTURES / "espn_nfl_summary.json").read_text())
    detail = normalize_espn_summary(
        payload,
        espn_event_id="401873139",
        fetched_at="2026-12-21T19:00:00-08:00",
    )

    assert detail.status == "live"
    assert detail.projected_starters is None
    assert detail.game_leaders is None
    assert detail.season_team_stats is None
    assert detail.matchup_prediction is None
    assert detail.injuries is None


def test_scheduled_route_includes_projected_starters_from_depth_charts() -> None:
    payload = _payload()
    depth = json.loads((FIXTURES / "espn_nfl_depth_charts_preview.json").read_text())

    async def fake_depth(team_id: str) -> dict:
        return depth[team_id]

    async def fake_roster(team_id: str) -> dict:
        jerseys = {
            "34": [("4432577", "C.J. Stroud", "7")],
            "21": [("4360698", "Joe Milton III", "2")],
        }
        items = [
            {"id": player_id, "displayName": name, "jersey": jersey}
            for player_id, name, jersey in jerseys.get(team_id, [])
        ]
        return {"athletes": [{"position": "offense", "items": items}]}

    with (
        patch(
            "app.domains.nfl.game_detail.fetch_espn_summary",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "app.domains.nfl.game_detail.fetch_espn_depth_chart",
            new=AsyncMock(side_effect=fake_depth),
        ),
        patch(
            "app.providers.espn.nfl_roster.fetch_espn_roster",
            new=AsyncMock(side_effect=fake_roster),
        ),
    ):
        res = client.get("/api/nfl/games/401873140")

    assert res.status_code == 200
    body = res.json()
    starters = body["projected_starters"]
    assert starters["note"] == "from each team's depth chart"
    away_names = [row["name"] for row in starters["away"]]
    home_names = [row["name"] for row in starters["home"]]
    assert "C.J. Stroud" in away_names
    assert "Joe Milton III" in home_names
    assert starters["away"][0]["position"] == "QB"
    assert starters["away"][0]["jersey"] == "7"
    assert starters["home"][0]["jersey"] == "2"
