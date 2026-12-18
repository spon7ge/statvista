"""ProphetX tennis snapshots: match lines and player props only."""

from __future__ import annotations

import pytest

from src.scrapers.snapshot_io import read_snapshot
from src.scrapers.tennis import tennis_prophetx as px


def test_is_match_event_requires_two_competitors() -> None:
    match = {
        "name": "Greet Minnen at Lisa Pigato",
        "competitors": [{"name": "Greet Minnen"}, {"name": "Lisa Pigato"}],
    }
    outright = {
        "name": "Wimbledon Winner",
        "competitors": [{"name": "Aryna Sabalenka"}, {"name": "Iga Swiatek"}, {"name": "Field"}],
    }
    assert px.is_match_event(match) is True
    assert px.is_match_event(outright) is False
    assert px.is_match_event({"name": "Empty", "competitors": []}) is False


def test_configured_tournament_ids_rejects_junk(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROPHETX_TENNIS_TOURNAMENT_IDS", "5065,nope")
    with pytest.raises(ValueError, match="comma-separated integers"):
        px.configured_tournament_ids()


def test_extract_keeps_game_lines_and_aces() -> None:
    markets = [
        {
            "id": 1,
            "name": "Moneyline",
            "type": "moneyline",
            "subType": "moneyline",
            "selections": [
                [{"name": "Greet Minnen", "odds": -180, "stake": 40, "competitorId": 11}],
                [{"name": "Lisa Pigato", "odds": 150, "stake": 25, "competitorId": 22}],
            ],
        },
        {
            "id": 2,
            "name": "Game Spread",
            "type": "spread",
            "subType": "spread",
            "marketLines": [
                {
                    "favourite": True,
                    "selections": [
                        [{"name": "Greet Minnen", "odds": -110, "line": -3.5, "stake": 10}],
                        [{"name": "Lisa Pigato", "odds": -110, "line": 3.5, "stake": 12}],
                    ],
                }
            ],
        },
        {
            "id": 3,
            "name": "Total Games",
            "type": "total",
            "subType": "total",
            "marketLines": [
                {
                    "favourite": True,
                    "selections": [
                        [{"name": "Over 21.5", "odds": -105, "line": 21.5, "stake": 8}],
                        [{"name": "Under 21.5", "odds": -115, "line": 21.5, "stake": 9}],
                    ],
                }
            ],
        },
        {
            "id": 4,
            "name": "Total Sets",
            "type": "total",
            "subType": "total_sets",
            "marketLines": [
                {
                    "favourite": True,
                    "selections": [
                        [{"name": "Over 2.5", "odds": 120, "line": 2.5, "stake": 5}],
                        [{"name": "Under 2.5", "odds": -150, "line": 2.5, "stake": 6}],
                    ],
                }
            ],
        },
        {
            "id": 5,
            "name": "Set 1 Moneyline",
            "type": "moneyline",
            "subType": "first_set_moneyline",
            "selections": [
                [{"name": "Greet Minnen", "odds": -140, "stake": 4}],
                [{"name": "Lisa Pigato", "odds": 110, "stake": 4}],
            ],
        },
        {
            "id": 6,
            "name": "Greet Minnen Total Aces",
            "type": "player",
            "subType": "player_total_aces",
            "marketLines": [
                {
                    "favourite": True,
                    "selections": [
                        [{"name": "Over 4.5", "odds": -120, "line": 4.5, "stake": 7}],
                        [{"name": "Under 4.5", "odds": 100, "line": 4.5, "stake": 7}],
                    ],
                },
                {
                    "selections": [
                        [{"name": "Over 7.5", "odds": 180, "line": 7.5, "stake": 3}],
                        [{"name": "Under 7.5", "odds": -220, "line": 7.5, "stake": 3}],
                    ],
                },
            ],
        },
        {
            "id": 7,
            "name": "Wimbledon Winner",
            "type": "outright",
            "subType": "outright_winner",
            "selections": [[{"name": "Aryna Sabalenka", "odds": 300, "stake": 2}]],
        },
    ]
    team = px.extract_team_markets(markets)
    assert set(team) == {"moneyline", "spread", "total", "total_sets"}
    assert [row["name"] for row in team["moneyline"]] == ["Greet Minnen", "Lisa Pigato"]
    assert team["spread"][0]["line"] == -3.5
    assert team["total"][0]["line"] == 21.5
    assert team["total_sets"][0]["name"] == "Over 2.5"
    assert team["total_sets"][0]["line"] == 2.5

    props = px.extract_props(markets)
    assert [row["line"] for row in props] == [4.5, 7.5]
    assert props[0]["player"] == "Greet Minnen"
    assert props[0]["stat"] == "aces"
    assert props[0]["is_main"] is True
    assert props[1]["is_main"] is False


def test_write_snapshots_writes_props_and_team(tmp_path) -> None:
    event = {
        "id": 99,
        "name": "Greet Minnen at Lisa Pigato",
        "scheduled": "2026-12-18T10:30:00Z",
        "status": "not_started",
        "competitors": [
            {"id": 11, "name": "Greet Minnen", "seq": 0},
            {"id": 22, "name": "Lisa Pigato", "seq": 1},
        ],
        "tournament": {"id": 5065, "name": "ATP Challenger"},
    }
    markets = [
        {
            "id": 1,
            "name": "Moneyline",
            "type": "moneyline",
            "subType": "moneyline",
            "selections": [
                [{"name": "Greet Minnen", "odds": -180, "stake": 40}],
                [{"name": "Lisa Pigato", "odds": 150, "stake": 25}],
            ],
        }
    ]
    props_games, team_games = px.build_game_snapshots(
        [event],
        [{"eventId": 99, "markets": markets}],
        [{"eventId": 99, "markets": []}],
    )
    written_props, written_team = px.write_snapshots(
        props_games,
        team_games,
        props_path=str(tmp_path / "prophetx_tennis_props.json"),
        tournament_ids=[5065],
    )
    props_payload = read_snapshot(written_props)
    team_payload = read_snapshot(written_team)
    assert written_props.endswith("_props.parquet")
    assert "team" in written_team
    assert props_payload["league"] == "tennis"
    assert props_payload["source"] == "prophetx"
    assert props_payload["snapshot_kind"] == "props"
    assert props_payload["tournament_ids"] == [5065]
    assert team_payload["snapshot_kind"] == "team"
    assert "moneyline" in team_payload["games"][0]["team_markets"]
