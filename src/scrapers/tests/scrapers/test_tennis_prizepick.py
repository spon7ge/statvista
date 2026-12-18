"""PrizePicks tennis snapshots: match props and game lines only."""

from __future__ import annotations

import pytest

from src.scrapers.nfl.nfl_prizepick import Projection
from src.scrapers.snapshot_io import read_snapshot
from src.scrapers.tennis import tennis_prizepick as pp


def test_league_id_defaults_to_tennis_board() -> None:
    assert pp.LEAGUE_ID == 5
    assert pp.league_id() == 5


def test_league_id_rejects_junk(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PRIZEPICKS_TENNIS_LEAGUE_ID", "five")
    with pytest.raises(ValueError, match="integer"):
        pp.league_id()


def test_keep_projections_drops_set_by_set_props() -> None:
    rows = [
        Projection("A", "Sets Won", 0.5, "standard", "", "TENNIS"),
        Projection("A", "1st Set Games Won", 5.5, "standard", "", "TENNIS"),
        Projection("B", "Games Played", 19.5, "standard", "", "TENNIS"),
        Projection("B", "Set 2 Games Won", 4.5, "standard", "", "TENNIS"),
    ]
    kept = pp.keep_projections(rows)
    assert [row.stat_type for row in kept] == ["Sets Won", "Games Played"]


def test_save_projections_writes_props_and_team(tmp_path) -> None:
    rows = [Projection("Greet Minnen", "Sets Won", 0.5, "standard", "", "TENNIS")]
    props_path, team_path = pp.save_projections(
        rows, str(tmp_path / "props" / "prizepicks_tennis_props.json"), []
    )
    props = read_snapshot(props_path)
    team = read_snapshot(team_path)
    assert props["source"] == "PrizePicks"
    assert props["league"] == "TENNIS"
    assert props["projections"][0]["stat_type"] == "Sets Won"
    assert props["game_lines"] == []
    assert team["league"] == "TENNIS"
    assert team["projections"] == []
    assert team["game_lines"] == []
    assert team_path.endswith("_team.parquet")
