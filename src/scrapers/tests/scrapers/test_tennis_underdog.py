"""Underdog tennis snapshots: match props and game lines only."""

from __future__ import annotations

from src.scrapers.nba.nba_underdog import Pick
from src.scrapers.snapshot_io import read_snapshot
from src.scrapers.tennis import tennis_underdog as ud
from src.scrapers.underdog_team_lines import TeamLine, extract_team_lines


def test_keep_picks_drops_set_by_set_props() -> None:
    picks = [
        Pick("A", "sets_won", 0.5, None, "higher", None, 1.0, "TENNIS"),
        Pick("A", "period_1_games_won", 5.5, None, "higher", None, 1.0, "TENNIS"),
        Pick("B", "1st Set Games Played", 8.5, None, "higher", None, 1.0, "TENNIS"),
        Pick("B", "breakpoints_won", 4.5, None, "higher", None, 1.0, "TENNIS"),
    ]
    kept = ud.keep_picks(picks)
    assert [pick.stat_name for pick in kept] == ["sets_won", "breakpoints_won"]


def test_team_lines_accept_games_total() -> None:
    payload = {
        "games": [
            {
                "id": 1,
                "sport_id": "TENNIS",
                "title": "Pigato vs Minnen",
                "scheduled_at": "2026-12-18T10:30:00Z",
                "status": "scheduled",
            }
        ],
        "over_under_lines": [
            {
                "stat_value": "22.5",
                "over_under": {
                    "category": "core",
                    "appearance_stat": {"stat": "games", "match_id": 1},
                },
                "options": [
                    {"choice": "higher", "american_price": -110, "status": "active"},
                    {"choice": "lower", "american_price": -110, "status": "active"},
                ],
            }
        ],
    }
    lines = extract_team_lines(payload, frozenset({"TENNIS"}), markets=ud.TEAM_MARKETS)
    assert len(lines) == 2
    assert {line.market for line in lines} == {"total"}
    assert {line.side for line in lines} == {"over", "under"}


def test_save_picks_writes_props_and_team(tmp_path) -> None:
    picks = [Pick("Greet Minnen", "sets_won", 0.5, None, "higher", -120, 1.0, "TENNIS")]
    team = [
        TeamLine(
            market="moneyline",
            side="Greet Minnen",
            line=None,
            american=-150,
            event_name="Pigato vs Minnen",
            start_time="2026-12-18T10:30:00Z",
            sport_id="TENNIS",
        )
    ]
    props_path, team_path = ud.save_picks(
        picks, str(tmp_path / "props" / "underdog_tennis_props.json"), team
    )
    props = read_snapshot(props_path)
    team_payload = read_snapshot(team_path)
    assert props["source"] == "Underdog Fantasy"
    assert props["picks"][0]["stat_name"] == "sets_won"
    assert props["game_lines"] == []
    assert team_payload["picks"] == []
    assert team_payload["game_lines"][0]["market"] == "moneyline"
    assert team_path.endswith("_team.parquet")
