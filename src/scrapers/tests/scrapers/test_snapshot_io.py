"""Parquet snapshot round-trip for odds scraper exports."""

from __future__ import annotations

from pathlib import Path

from src.scrapers.snapshot_io import (
    parquet_path,
    read_snapshot,
    team_snapshot_path,
    write_props_and_team,
    write_snapshot,
)


def test_parquet_path_replaces_json_suffix(tmp_path) -> None:
    path = tmp_path / "draftkings_mlb.json"
    assert parquet_path(path) == tmp_path / "draftkings_mlb.parquet"
    assert parquet_path(tmp_path / "already.parquet") == tmp_path / "already.parquet"


def test_team_snapshot_path_uses_sibling_team_directory() -> None:
    props = (
        "/data/props/novig/nba/props/novig_nba_2026-12-16_203616_props.parquet"
    )
    assert team_snapshot_path(props) == Path(
        "/data/props/novig/nba/team/novig_nba_2026-12-16_203616_team.parquet"
    )


def test_team_snapshot_path_stays_beside_props_outside_props_dir() -> None:
    props = "/tmp/novig_nba_2026-12-16_203616_props.parquet"
    assert team_snapshot_path(props) == Path(
        "/tmp/novig_nba_2026-12-16_203616_team.parquet"
    )


def test_write_props_and_team_uses_league_subfolders(tmp_path) -> None:
    league = tmp_path / "fanduel" / "nfl"
    props = league / "props" / "fanduel_nfl_2026-12-16_210000.parquet"
    written_props, written_team = write_props_and_team(
        props,
        {"picks": [{"player": "A"}]},
        {"game_lines": [{"market": "Moneyline"}]},
    )
    assert written_props.parent == league / "props"
    assert written_team.parent == league / "team"
    assert written_team.name.endswith("_team.parquet")
    assert read_snapshot(written_props)["picks"][0]["player"] == "A"
    assert read_snapshot(written_team)["game_lines"][0]["market"] == "Moneyline"


def test_write_snapshot_round_trips_nested_payload(tmp_path) -> None:
    dest = tmp_path / "prizepicks_nfl.json"
    payload = {
        "source": "PrizePicks",
        "count": 1,
        "projections": [{"player": "A", "line": 1.5, "nested": {"ok": True}}],
    }
    written = write_snapshot(dest, payload)
    assert written.suffix == ".parquet"
    assert written.is_file()
    assert read_snapshot(written) == payload
