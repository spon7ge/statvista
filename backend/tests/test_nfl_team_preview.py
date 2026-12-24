"""Tests for GET /api/nfl/games/{espn_event_id}/team-preview."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import polars as pl
import pytest
from fastapi.testclient import TestClient

from app.domains.nfl.game_detail import normalize_espn_summary
from app.domains.nfl.schemas_team_preview import (
    NflTeamPreviewResponse,
    NflTeamPreviewTeam,
)
from app.domains.nfl.team_preview import get_nfl_team_preview
from app.main import app

client = TestClient(app)
FIXTURES = Path(__file__).parent / "fixtures"


def _preview() -> NflTeamPreviewResponse:
    return NflTeamPreviewResponse(
        side="away",
        team=NflTeamPreviewTeam(
            id="34", abbrev="HOU", name="Houston Texans", logo_url=None
        ),
        leaders=[],
        roster=[],
    )


def test_nfl_team_preview_route_200_shape_and_no_store() -> None:
    with patch(
        "app.domains.nfl.routes.get_nfl_team_preview",
        new=AsyncMock(return_value=_preview()),
    ):
        response = client.get("/api/nfl/games/401873140/team-preview?side=away")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["side"] == "away"
    assert response.json()["team"]["abbrev"] == "HOU"
    assert "leaders" in response.json()
    assert "roster" in response.json()


def test_nfl_team_preview_invalid_side_422() -> None:
    response = client.get("/api/nfl/games/401873140/team-preview?side=midwest")
    assert response.status_code == 422


def test_nfl_team_preview_lookup_error_404() -> None:
    with patch(
        "app.domains.nfl.routes.get_nfl_team_preview",
        new=AsyncMock(side_effect=LookupError("missing")),
    ):
        response = client.get("/api/nfl/games/401873140/team-preview?side=home")
    assert response.status_code == 404
    assert response.headers["cache-control"] == "no-store"


def test_nfl_team_preview_upstream_error_502() -> None:
    with patch(
        "app.domains.nfl.routes.get_nfl_team_preview",
        new=AsyncMock(side_effect=RuntimeError("upstream unavailable")),
    ):
        response = client.get("/api/nfl/games/401873140/team-preview?side=away")
    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"


def _scheduled_detail():
    payload = json.loads(
        (FIXTURES / "espn_nfl_summary_scheduled.json").read_text()
    )
    return normalize_espn_summary(
        payload,
        espn_event_id="401873140",
        fetched_at="2026-12-22T13:00:00-08:00",
    )


def _roster_payload() -> dict:
    return {
        "athletes": [
            {
                "position": "offense",
                "items": [
                    {
                        "id": "4432577",
                        "displayName": "C.J. Stroud",
                        "shortName": "C.J. Stroud",
                        "jersey": "7",
                        "position": {"abbreviation": "QB"},
                    },
                    {
                        "id": "4429205",
                        "displayName": "Woody Marks",
                        "shortName": "W. Marks",
                        "jersey": "27",
                        "position": {"abbreviation": "RB"},
                    },
                    {
                        "id": "4241478",
                        "displayName": "Nico Collins",
                        "shortName": "N. Collins",
                        "jersey": "12",
                        "position": {"abbreviation": "WR"},
                    },
                ],
            },
            {
                "position": "defense",
                "items": [
                    {
                        "id": "4426348",
                        "displayName": "Will Anderson Jr.",
                        "shortName": "W. Anderson Jr.",
                        "jersey": "51",
                        "position": {"abbreviation": "DE"},
                    }
                ],
            },
        ]
    }


def _tables() -> dict[str, pl.DataFrame]:
    return {
        "rosters": pl.DataFrame(
            {
                "espn_id": ["4432577", "4429205", "4241478", "4426348"],
                "gsis_id": ["00-0039163", "00-0040583", "00-0036554", "00-0039108"],
            }
        ),
        "player_reg": pl.DataFrame(
            {
                "player_id": ["00-0039163", "00-0040583", "00-0036554", "00-0039108"],
                "games": [13, 12, 11, 12],
                "completions": [305, 0, 0, 0],
                "attempts": [478, 0, 0, 0],
                "passing_yards": [3494, 0, 0, 0],
                "passing_tds": [26, 0, 0, 0],
                "passing_interceptions": [6, 0, 0, 0],
                "sacks_suffered": [28, 0, 0, 0],
                "sack_yards_lost": [-175, 0, 0, 0],
                "carries": [38, 137, 2, 0],
                "rushing_yards": [188, 489, 12, 0],
                "rushing_tds": [1, 2, 0, 0],
                "receptions": [0, 25, 56, 0],
                "targets": [0, 32, 86, 0],
                "receiving_yards": [0, 177, 736, 0],
                "receiving_tds": [0, 0, 6, 0],
                "def_tackles_solo": [0, 0, 0, 24],
                "def_tackle_assists": [0, 0, 0, 22],
                "def_tackles_with_assist": [0, 0, 0, 2],
                "def_tackles_for_loss": [0, 0, 0, 16],
                "def_sacks": [0.0, 0.0, 0.0, 11.5],
                "def_pass_defended": [0, 0, 0, 1],
                "def_interceptions": [0, 0, 0, 1],
                "def_interception_yards": [0, 0, 0, 35],
                "def_tds": [0, 0, 0, 1],
            }
        ),
        "pbp": pl.DataFrame(
            {
                "season_type": ["REG"] * 9,
                "passer_player_id": [
                    "00-0039163",
                    "00-0039163",
                    "00-0039163",
                    None,
                    None,
                    "00-0039163",
                    "00-0039163",
                    None,
                    None,
                ],
                "rusher_player_id": [
                    None,
                    None,
                    None,
                    "00-0040583",
                    "00-0040583",
                    None,
                    None,
                    None,
                    None,
                ],
                "receiver_player_id": [
                    "00-0036554",
                    "00-0036554",
                    "00-0099999",
                    None,
                    None,
                    "00-0040583",
                    "00-0040583",
                    None,
                    None,
                ],
                "complete_pass": [1, 1, 1, 0, 0, 1, 1, 0, 0],
                "rush_attempt": [0, 0, 0, 1, 1, 0, 0, 0, 0],
                "yards_gained": [32.0, 45.0, 63.0, 8.0, 14.0, 12.0, 22.0, 0.0, 0.0],
                "interception": [0, 0, 0, 0, 0, 0, 0, 1, 1],
                "interception_player_id": [
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    "00-0039108",
                    "00-0039108",
                ],
                "return_yards": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 12.0, 35.0],
            }
        ),
    }


@pytest.mark.asyncio
async def test_team_preview_roster_includes_passing_rushing_and_receiving_rates() -> None:
    tables = _tables()

    def read(name: str, *, previous: bool = False):
        del previous
        return tables[name]

    with (
        patch(
            "app.domains.nfl.team_preview.get_game_detail",
            new=AsyncMock(return_value=_scheduled_detail()),
        ),
        patch(
            "app.domains.nfl.team_preview.fetch_espn_roster",
            new=AsyncMock(return_value=_roster_payload()),
        ),
        patch("app.domains.nfl.team_preview.load_nfl_table", side_effect=read),
    ):
        result = await get_nfl_team_preview("401873140", "away")

    by_id = {row.player_id: row for row in result.roster}
    stroud = by_id["4432577"]
    marks = by_id["4429205"]
    collins = by_id["4241478"]

    assert stroud.gp == 13
    assert stroud.pass_cmp == "305"
    assert stroud.pass_att == "478"
    assert stroud.pass_pct == "63.8"
    assert stroud.pass_att_g == "36.8"
    assert stroud.pass_yds == "3494"
    assert stroud.pass_avg == "7.3"
    assert stroud.pass_yds_g == "268.8"
    assert stroud.pass_td == "26"
    assert stroud.ints == "6"
    assert stroud.pass_rtg == "98.6"
    assert stroud.pass_td_pct == "5.4"
    assert stroud.pass_int_pct == "1.3"
    assert stroud.pass_lng == "63"
    assert stroud.pass_sck == "28"
    assert stroud.pass_sck_yds == "175"

    assert marks.gp == 12
    assert marks.rush_att == "137"
    assert marks.rush_att_g == "11.4"
    assert marks.rush_yds == "489"
    assert marks.rush_ypc == "3.6"
    assert marks.rush_yds_g == "40.8"
    assert marks.rush_td == "2"
    assert marks.rush_lng == "14"
    assert marks.scrim_plays == "162"
    assert marks.scrim_yds == "666"

    assert collins.gp == 11
    assert collins.rec == "56"
    assert collins.rec_tgt == "86"
    assert collins.rec_g == "5.1"
    assert collins.rec_yds == "736"
    assert collins.rec_avg == "13.1"
    assert collins.rec_yds_g == "66.9"
    assert collins.rec_td == "6"
    assert collins.rec_lng == "45"
    assert collins.scrim_plays == "58"
    assert collins.scrim_yds == "748"

    anderson = by_id["4426348"]
    assert anderson.gp == 12
    assert anderson.def_tkl == "24"
    assert anderson.def_ast == "22"
    assert anderson.def_comb == "46"
    assert anderson.def_tfl == "16"
    assert anderson.sacks == "11.5"
    assert anderson.def_pdef == "1"
    assert anderson.def_int == "1"
    assert anderson.def_int_yds == "35"
    assert anderson.def_int_avg == "35.0"
    assert anderson.def_td == "1"
    assert anderson.def_int_lng == "35"


@pytest.mark.asyncio
async def test_team_preview_passing_leader_includes_roster_display_name() -> None:
    tables = _tables()

    def read(name: str, *, previous: bool = False):
        del previous
        return tables[name]

    with (
        patch(
            "app.domains.nfl.team_preview.get_game_detail",
            new=AsyncMock(return_value=_scheduled_detail()),
        ),
        patch(
            "app.domains.nfl.team_preview.fetch_espn_roster",
            new=AsyncMock(return_value=_roster_payload()),
        ),
        patch("app.domains.nfl.team_preview.load_nfl_table", side_effect=read),
    ):
        result = await get_nfl_team_preview("401873140", "away")

    passing = next(card for card in result.leaders if card.key == "pass_yds")
    assert passing.last_name == "Stroud"
    assert passing.name == "C.J. Stroud"


@pytest.mark.asyncio
async def test_team_preview_roster_name_is_full_display_name() -> None:
    tables = _tables()

    def read(name: str, *, previous: bool = False):
        del previous
        return tables[name]

    with (
        patch(
            "app.domains.nfl.team_preview.get_game_detail",
            new=AsyncMock(return_value=_scheduled_detail()),
        ),
        patch(
            "app.domains.nfl.team_preview.fetch_espn_roster",
            new=AsyncMock(return_value=_roster_payload()),
        ),
        patch("app.domains.nfl.team_preview.load_nfl_table", side_effect=read),
    ):
        result = await get_nfl_team_preview("401873140", "away")

    by_id = {row.player_id: row for row in result.roster}
    assert by_id["4429205"].name == "Woody Marks"
    assert by_id["4241478"].name == "Nico Collins"
    assert by_id["4426348"].name == "Will Anderson Jr."
    assert by_id["4429205"].name != "W. Marks"
