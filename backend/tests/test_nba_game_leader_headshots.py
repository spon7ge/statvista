"""Scheduled NBA game leaders use the same profile headshot URL."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.domains.nba.game_detail import _attach_game_leaders
from app.domains.nba.schemas_game_detail import GameDetailTeam, NbaGameDetail
from app.providers.espn.nba_roster import headshot_url_for


def _scheduled_detail() -> NbaGameDetail:
    return NbaGameDetail(
        espn_event_id="401909101",
        status="scheduled",
        status_label="7:00 PM ET",
        venue="Chase Center",
        away=GameDetailTeam(
            id="7",
            abbrev="DEN",
            name="Denver Nuggets",
            score=None,
            color="#0E2240",
        ),
        home=GameDetailTeam(
            id="9",
            abbrev="GS",
            name="Golden State Warriors",
            score=None,
            color="#1D428A",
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
        fetched_at="2026-12-24T00:00:00Z",
    )


@pytest.mark.asyncio
async def test_game_leaders_use_profile_headshot_when_summary_omits_player():
    """Ranks can pick Curry even when ESPN's summary leaders list someone else."""
    payload = {
        "leaders": [
            {
                "team": {"id": "9"},
                "leaders": [
                    {
                        "name": "pointsPerGame",
                        "leaders": [
                            {
                                "displayValue": "18.6",
                                "athlete": {
                                    "id": "5175737",
                                    "displayName": "Yaxel Lendeborg",
                                    "headshot": {
                                        "href": "https://example.test/lendeborg.png"
                                    },
                                },
                            }
                        ],
                    }
                ],
            }
        ]
    }
    picks = [
        {
            "key": "ppg",
            "label": "PPG",
            "rank": 5,
            "value": "28.9",
            "name": "Stephen Curry",
            "player_key": "stephen curry",
            "team_abbrev": "GS",
            "side": "home",
        }
    ]
    roster = {
        "stephen curry": {
            "espn_id": "3975",
            "position": "G",
            "team_abbrev": "GS",
            "headshot_url": headshot_url_for("3975"),
        }
    }

    with (
        patch(
            "app.domains.nba.game_detail.game_leader_picks",
            return_value=picks,
        ),
        patch(
            "app.domains.nba.game_detail.get_nba_player_index",
            new=AsyncMock(return_value=roster),
        ),
    ):
        detail = await _attach_game_leaders(_scheduled_detail(), payload)

    assert detail.game_leaders is not None
    card = detail.game_leaders.leaders[0]
    assert card.name == "Stephen Curry"
    assert card.player_id == "3975"
    assert card.headshot_url == headshot_url_for("3975")
