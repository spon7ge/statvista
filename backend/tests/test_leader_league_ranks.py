"""Preview leaders use the league rank from the season-log ranks file."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from app.domains.betting import season_log_cache as cache
from app.domains.betting.season_ranks import (
    game_leader_picks,
    leader_stat,
    load_player_ranks,
    summary_athlete_index,
)
from app.domains.nba.game_leaders import cards_from_rank_picks
from app.domains.nba.schemas_game_detail import GameDetailTeam
from app.domains.nba.team_preview import get_nba_team_preview
from app.providers.espn.nba_team_player_stats import (
    build_team_leaders,
    merge_roster_rows,
    parse_byathlete_stat_map,
    parse_roster_athletes,
)


def _team(team_id: str, abbrev: str) -> GameDetailTeam:
    return GameDetailTeam(
        id=team_id, abbrev=abbrev, name=abbrev, score=None, color="#000000"
    )


def _category(name: str, player: str, value: str) -> dict:
    return {
        "name": name,
        "leaders": [
            {
                "displayValue": value,
                "athlete": {"id": "9", "displayName": player},
            }
        ],
    }


def _summary() -> dict:
    return {
        "leaders": [
            {
                "team": {"id": "away"},
                "leaders": [
                    _category("pointsPerGame", "Luka Doncic", "30.0"),
                    _category("reboundsPerGame", "Luka Doncic", "8.0"),
                    _category("assistsPerGame", "Luka Doncic", "9.0"),
                ],
            },
            {
                "team": {"id": "home"},
                "leaders": [
                    _category("pointsPerGame", "Jayson Tatum", "28.0"),
                    _category("reboundsPerGame", "Jayson Tatum", "9.0"),
                    _category("assistsPerGame", "Jayson Tatum", "5.0"),
                ],
            },
        ]
    }


_RANKS = {
    "luka doncic": {
        "pts": "36.1",
        "pts_rank": 1,
        "reb": "6.6",
        "reb_rank": 53,
        "ast": "7.7",
        "ast_rank": 7,
    },
    "jayson tatum": {
        "pts": "27.1",
        "pts_rank": 8,
        "reb": "7.2",
        "reb_rank": 40,
        "ast": "6.8",
        "ast_rank": 15,
    },
    "alpha guard": {
        "pts": "20.4",
        "pts_rank": 44,
        "reb": "4.0",
        "reb_rank": 160,
        "ast": "8.1",
        "ast_rank": 6,
        "stl": "1.4",
        "stl_rank": 22,
        "blk": "0.2",
        "blk_rank": 240,
    },
    "beta center": {
        "pts": "14.2",
        "pts_rank": 90,
        "reb": "11.0",
        "reb_rank": 5,
        "ast": "2.0",
        "ast_rank": 110,
        "stl": "0.4",
        "stl_rank": 200,
        "blk": "2.1",
        "blk_rank": 3,
    },
}


def test_game_leaders_use_the_league_rank_for_every_stat():
    players = {
        "luka doncic": {
            **_RANKS["luka doncic"],
            "name": "Luka Doncic",
            "team": "LAL",
        },
        "jayson tatum": {
            **_RANKS["jayson tatum"],
            "name": "Jayson Tatum",
            "team": "BOS",
        },
    }
    picks = game_leader_picks("nba", "LAL", "BOS", players=players)
    leaders = cards_from_rank_picks(picks, summary_athlete_index(_summary()))
    assert leaders is not None
    by_key = {card.key: card for card in leaders.leaders}
    assert by_key["ppg"].last_name == "Doncic"
    assert by_key["ppg"].value == "36.1"
    assert by_key["ppg"].rank == 1
    assert by_key["rpg"].last_name == "Tatum"
    assert by_key["rpg"].value == "7.2"
    assert by_key["rpg"].rank == 40
    assert by_key["apg"].last_name == "Doncic"
    assert by_key["apg"].value == "7.7"
    assert by_key["apg"].rank == 7


def test_team_leaders_use_the_league_rank_for_every_stat():
    from tests.test_nba_team_preview import _byathlete_payload, _roster_payload

    athletes = parse_roster_athletes(_roster_payload())
    stats = parse_byathlete_stat_map(_byathlete_payload())
    roster = merge_roster_rows(athletes, stats)
    leaders = build_team_leaders(roster, stats)
    stamped = [
        card.model_copy(
            update=_stamp(card.key, roster, card.player_id)
        )
        for card in leaders
    ]
    by_key = {card.key: card for card in stamped}
    assert by_key["ppg"].rank == 44
    assert by_key["ppg"].value == "20.4"
    assert by_key["rpg"].rank == 5
    assert by_key["apg"].rank == 6
    assert by_key["bpg"].rank == 3
    assert by_key["spg"].rank == 22


def _stamp(key: str, roster, player_id: str) -> dict:
    name = next(row.name for row in roster if row.player_id == player_id)
    value, rank = leader_stat(_RANKS, name, key)
    assert value is not None and rank is not None
    return {"value": value, "rank": rank}


def test_load_player_ranks_reads_the_file(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    (tmp_path / "nba_ranks.json").write_text(
        json.dumps({"version": 1, "players": _RANKS})
    )
    loaded = load_player_ranks("nba")
    assert loaded["luka doncic"]["pts_rank"] == 1
    assert load_player_ranks("wnba") == {}


@pytest.mark.asyncio
async def test_team_preview_stamps_league_ranks_on_both_sides():
    from tests.test_nba_team_preview import _roster_payload, _scheduled_detail

    with (
        patch(
            "app.domains.nba.team_preview.get_game_detail",
            new=AsyncMock(return_value=_scheduled_detail()),
        ),
        patch(
            "app.domains.nba.team_preview.fetch_espn_roster",
            new=AsyncMock(return_value=_roster_payload()),
        ),
        patch(
            "app.domains.nba.team_preview.load_player_ranks",
            return_value=_RANKS,
        ),
    ):
        away = await get_nba_team_preview("401810001", "away")
        home = await get_nba_team_preview("401810001", "home")

    assert {card.key: card.rank for card in away.leaders} == {
        "ppg": 44,
        "rpg": 5,
        "apg": 6,
        "bpg": 3,
        "spg": 22,
    }
    assert {card.key: card.rank for card in home.leaders} == {
        card.key: card.rank for card in away.leaders
    }
