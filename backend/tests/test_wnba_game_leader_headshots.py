"""Scheduled WNBA game leaders use the same profile headshot URL."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.domains.wnba.game_detail import _attach_game_leaders
from app.domains.wnba.schemas_game_detail import GameDetailTeam, WnbaGameDetail
from app.providers.espn.wnba_roster import headshot_url_for


def _scheduled_detail() -> WnbaGameDetail:
    return WnbaGameDetail(
        espn_event_id="401942656",
        status="scheduled",
        status_label="1:00 PM ET",
        venue="Target Center",
        away=GameDetailTeam(
            id="19",
            abbrev="CHI",
            name="Chicago Sky",
            score=None,
            color="#F4C430",
        ),
        home=GameDetailTeam(
            id="8",
            abbrev="MIN",
            name="Minnesota Lynx",
            score=None,
            color="#266092",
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
    """Ranks can pick Miles even when ESPN's summary leaders list someone else."""
    payload = {
        "leaders": [
            {
                "team": {"id": "8"},
                "leaders": [
                    {
                        "name": "pointsPerGame",
                        "leaders": [
                            {
                                "displayValue": "18.6",
                                "athlete": {
                                    "id": "999",
                                    "displayName": "Someone Else",
                                    "headshot": {
                                        "href": "https://example.test/other.png"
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
            "rank": 9,
            "value": "19.2",
            "name": "Olivia Miles",
            "player_key": "olivia miles",
            "team_abbrev": "MIN",
            "side": "home",
        }
    ]
    roster = {
        "olivia miles": {
            "espn_id": "4433402",
            "position": "G",
            "team_abbrev": "MIN",
            "headshot_url": headshot_url_for("4433402"),
        }
    }

    with (
        patch(
            "app.domains.wnba.game_detail.game_leader_picks",
            return_value=picks,
        ),
        patch(
            "app.domains.wnba.game_detail.get_wnba_player_index",
            new=AsyncMock(return_value=roster),
        ),
    ):
        detail = await _attach_game_leaders(_scheduled_detail(), payload)

    assert detail.game_leaders is not None
    card = detail.game_leaders.leaders[0]
    assert card.last_name == "Miles"
    assert card.player_id == "4433402"
    assert card.headshot_url == headshot_url_for("4433402")
