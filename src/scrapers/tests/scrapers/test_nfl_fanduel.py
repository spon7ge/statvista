"""NFL FanDuel page, tabs, and stat names. No live network."""

from __future__ import annotations

from pathlib import Path

from src.scrapers.nfl import nfl_fanduel as fd


def test_targets_nfl_page() -> None:
    assert fd._DEFAULT_CONFIG["sport_allowlist"] == ["NFL"]
    assert fd._DEFAULT_CONFIG["fd_page_id"] == "nfl"
    assert fd._DEFAULT_CONFIG["fd_competition_names"] == ["NFL"]
    tabs = fd._DEFAULT_CONFIG["fd_event_tabs"]
    assert "passing-props" in tabs
    assert "rushing-props" in tabs
    assert "receiving-props" in tabs
    assert "player-points" not in tabs


def test_sport_to_league_maps_nfl_only() -> None:
    assert fd.sport_to_league("NFL") == "nfl"
    assert fd.sport_to_league(" nfl ") == "nfl"
    assert fd.sport_to_league("NBA") is None
    assert fd.sport_to_league("MLB") is None


def test_match_stat_uses_nfl_names() -> None:
    assert fd.match_stat("Passing Yards") == "passing_yards"
    assert fd.match_stat("Rushing + Receiving Yards") == "rushing_receiving_yards"
    assert fd.match_stat("Rushing Yards") == "rushing_yards"
    assert fd.match_stat("Receiving Yards") == "receiving_yards"
    assert fd.match_stat("Receptions") == "receptions"
    assert fd.match_stat("Passing Touchdowns") == "passing_touchdowns"
    assert fd.match_stat("Anytime Touchdown Scorer") == "touchdowns"
    assert fd.match_stat("Pass Completions") == "passing_completions"
    assert fd.match_stat("Interceptions Thrown") == "interceptions"


def test_save_picks_splits_props_and_team_folders(tmp_path) -> None:
    from src.scrapers.snapshot_io import read_snapshot

    props_path = tmp_path / "nfl" / "props" / "fanduel_nfl_2026-12-16_210000.parquet"
    pick = fd.Pick(
        full_name="Patrick Mahomes",
        stat_name="passing_yards",
        stat_value=275.5,
        updated_at=None,
        choice="over",
        american_price=-115,
        decimal_price=None,
        implied_probability=None,
        sport_id="NFL",
    )
    line = fd.GameLine(
        market="Moneyline",
        side="Kansas City Chiefs",
        line=None,
        american=-150,
        event_name="Chiefs @ Bills",
        start_time=None,
        sport_id="NFL",
    )
    written_props, written_team = fd.save_picks([pick], str(props_path), game_lines=[line])
    props_file = Path(written_props)
    team_file = Path(written_team)
    assert props_file.parent.name == "props"
    assert team_file.parent.name == "team"
    assert props_file.parent.parent == team_file.parent.parent == tmp_path / "nfl"
    assert read_snapshot(written_props)["picks"][0]["full_name"] == "Patrick Mahomes"
    assert read_snapshot(written_props)["game_lines"] == []
    assert read_snapshot(written_team)["game_lines"][0]["market"] == "Moneyline"
    assert read_snapshot(written_team)["picks"] == []


def test_game_markets_are_not_player_props() -> None:
    assert fd.is_game_market("Moneyline")
    assert fd.is_game_market("Point Spread")
    assert fd.is_game_market("Total Points")
    assert fd.is_game_market("First Touchdown Scorer")
    assert not fd.is_game_market("Patrick Mahomes - Passing Yards")
    assert not fd.is_game_market("Justin Tucker - Kicking Points")
