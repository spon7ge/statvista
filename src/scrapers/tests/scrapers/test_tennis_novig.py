"""Novig tennis snapshots: match lines and player props only."""

from __future__ import annotations

from src.scrapers.snapshot_io import read_snapshot
from src.scrapers.tennis import tennis_novig as nv


def _outcomes(left: str, left_prob: float, right: str, right_prob: float) -> list[dict]:
    return [
        {"description": left, "available": left_prob, "orders": []},
        {"description": right, "available": right_prob, "orders": []},
    ]


def _board() -> list[dict]:
    return [
        {
            "id": "ml",
            "type": "MONEY",
            "strike": 0.0,
            "outcomes": _outcomes("L. Pigato", 0.27, "G. Minnen", 0.73),
        },
        {
            "id": "spread-main",
            "type": "SPREAD",
            "strike": 4.5,
            "outcomes": _outcomes("L. Pigato +4.5", 0.51, "G. Minnen -4.5", 0.49),
        },
        {
            "id": "spread-alt",
            "type": "SPREAD",
            "strike": 8.5,
            "outcomes": _outcomes("L. Pigato +8.5", 0.9, "G. Minnen -8.5", 0.1),
        },
        {
            "id": "total-main",
            "type": "TOTAL",
            "strike": 20.5,
            "outcomes": _outcomes("Over 20.5", 0.49, "Under 20.5", 0.51),
        },
        {
            "id": "sets",
            "type": "TOTAL_SETS",
            "strike": 2.5,
            "outcomes": _outcomes("Over 2.5", 0.36, "Under 2.5", 0.64),
        },
        {
            "id": "set-spread",
            "type": "SET_SPREAD",
            "strike": 1.5,
            "outcomes": _outcomes("L. Pigato +1.5", 0.5, "G. Minnen -1.5", 0.5),
        },
        {
            "id": "first-set",
            "type": "FIRST_SET_MONEYLINE",
            "strike": 0.0,
            "outcomes": _outcomes("L. Pigato", 0.33, "G. Minnen", 0.67),
        },
        {
            "id": "aces",
            "type": "ACES",
            "strike": 4.5,
            "player": {"id": "p1", "full_name": "Greet Minnen"},
            "outcomes": _outcomes("Over 4.5", 0.48, "Under 4.5", 0.52),
        },
        {
            "id": "aces-alt",
            "type": "ACES",
            "strike": 8.5,
            "player": {"id": "p1", "full_name": "Greet Minnen"},
            "outcomes": _outcomes("Over 8.5", 0.12, "Under 8.5", 0.88),
        },
        {
            "id": "winner",
            "type": "TOURNAMENT_WINNER",
            "strike": 0.0,
            "outcomes": _outcomes("G. Minnen", 0.04, "Field", 0.96),
        },
    ]


def test_extract_keeps_match_lines_and_player_props() -> None:
    markets = _board()
    team = nv.extract_team_markets(markets)
    assert set(team) == {"moneyline", "spread", "total", "set_spread", "total_sets"}
    assert [row["name"] for row in team["moneyline"]] == ["L. Pigato", "G. Minnen"]
    assert team["total"][0]["line"] == 20.5
    assert team["total_sets"][0]["line"] == 2.5
    assert abs(float(team["spread"][0]["line"])) == 4.5
    assert abs(float(team["set_spread"][0]["line"])) == 1.5

    props = nv.extract_props(markets)
    assert len(props) == 2
    main = next(row for row in props if row["is_main"])
    assert main["player"] == "Greet Minnen"
    assert main["stat"] == "aces"
    assert main["line"] == 4.5
    assert all(row["stat"] == "aces" for row in props)


def test_unknown_player_over_under_is_a_prop() -> None:
    markets = [
        {
            "id": "df",
            "type": "BREAK_POINTS_WON",
            "strike": 3.5,
            "player": {"id": "p2", "name": "Lisa Pigato"},
            "outcomes": _outcomes("Over 3.5", 0.5, "Under 3.5", 0.5),
        }
    ]
    props = nv.extract_props(markets)
    assert len(props) == 1
    assert props[0]["stat"] == "break_points_won"
    assert props[0]["player"] == "Lisa Pigato"


def test_write_snapshots_writes_props_and_team(tmp_path) -> None:
    event = {
        "id": "evt-1",
        "description": "G. Minnen @ L. Pigato",
        "status": "OPEN_PREGAME",
        "game": {
            "scheduled_start": "2026-12-18T10:30:00+00:00",
            "homeTeam": {"id": "h", "name": "Lisa Pigato"},
            "awayTeam": {"id": "a", "name": "Greet Minnen"},
        },
    }
    props_games, team_games = nv.build_game_snapshots([event], {"evt-1": _board()})
    written_props, written_team = nv.write_snapshots(
        props_games,
        team_games,
        props_path=str(tmp_path / "novig_tennis_props.json"),
    )
    props_payload = read_snapshot(written_props)
    team_payload = read_snapshot(written_team)
    assert props_payload["source"] == "novig"
    assert props_payload["league"] == "tennis"
    assert props_payload["snapshot_kind"] == "props"
    assert team_payload["snapshot_kind"] == "team"
    assert team_payload["games"][0]["team_markets"]["moneyline"]
    assert "first_set" not in team_payload["games"][0]["team_markets"]
    assert props_payload["games"][0]["props"][0]["player"] == "Greet Minnen"
