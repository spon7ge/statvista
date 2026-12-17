"""Kalshi NFL snapshots: full-game team lines and player props only."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest

from src.scrapers.nfl import nfl_kalshi as kx
from src.scrapers.snapshot_io import read_snapshot

NOW = datetime(2026, 12, 16, 20, 0, tzinfo=timezone.utc)
GAME = "26DEC21NEKC"


def _market(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "ticker": "KXNFLGAME-26DEC21NEKC-NE",
        "event_ticker": "KXNFLGAME-26DEC21NEKC",
        "title": "New England wins",
        "yes_sub_title": "New England",
        "no_sub_title": "New England",
        "yes_bid_dollars": "0.2700",
        "yes_ask_dollars": "0.3300",
        "no_bid_dollars": "0.6700",
        "no_ask_dollars": "0.7300",
        "yes_ask_size_fp": "42.00",
        "no_ask_size_fp": "10.00",
        "custom_strike": {"football_team": "ne-id"},
        "occurrence_datetime": "2026-12-22T04:15:00Z",
        "status": "active",
        "floor_strike": None,
    }
    base.update(overrides)
    return base


def _board() -> list[dict[str, Any]]:
    return [
        _market(),
        _market(
            ticker="KXNFLGAME-26DEC21NEKC-KC",
            yes_sub_title="Kansas City",
            title="Kansas City wins",
            yes_ask_dollars="0.7000",
            yes_bid_dollars="0.6500",
            yes_ask_size_fp="8.00",
            custom_strike={"football_team": "kc-id"},
        ),
        _market(
            ticker="KXNFLSPREAD-26DEC21NEKC-NE8",
            event_ticker="KXNFLSPREAD-26DEC21NEKC",
            title="New England wins by over 7.5 points?",
            yes_sub_title="New England wins by over 7.5 points",
            yes_ask_dollars="0.4800",
            no_ask_dollars="0.5400",
            yes_ask_size_fp="20.00",
            no_ask_size_fp="15.00",
            floor_strike=7.5,
            custom_strike={"football_team": "ne-id"},
        ),
        _market(
            ticker="KXNFLSPREAD-26DEC21NEKC-NE21",
            event_ticker="KXNFLSPREAD-26DEC21NEKC",
            title="New England wins by over 20.5 points?",
            yes_sub_title="New England wins by over 20.5 points",
            yes_ask_dollars="0.0500",
            no_ask_dollars="0.9600",
            floor_strike=20.5,
        ),
        _market(
            ticker="KXNFLTOTAL-26DEC21NEKC-46",
            event_ticker="KXNFLTOTAL-26DEC21NEKC",
            title="Full Game: over 45.5 points scored?",
            yes_sub_title="Over 45.5 points",
            yes_ask_dollars="0.5100",
            no_ask_dollars="0.5100",
            yes_ask_size_fp="100.00",
            no_ask_size_fp="90.00",
            floor_strike=45.5,
            custom_strike=None,
        ),
        _market(
            ticker="KXNFLPASSYDS-26DEC21NEKC-NEMAYE10-275",
            event_ticker="KXNFLPASSYDS-26DEC21NEKC",
            title="Drake Maye: 275+ passing yards",
            yes_sub_title="Drake Maye: 275+",
            yes_ask_dollars="0.4000",
            no_ask_dollars="0.6200",
            yes_ask_size_fp="12.00",
            no_ask_size_fp="9.00",
            floor_strike=274.5,
            custom_strike={"football_player": "maye-id", "football_team": "ne-id"},
        ),
        _market(
            ticker="KXNFLPASSYDS-26DEC21NEKC-NEMAYE10-375",
            event_ticker="KXNFLPASSYDS-26DEC21NEKC",
            title="Drake Maye: 375+ passing yards",
            yes_sub_title="Drake Maye: 375+",
            yes_ask_dollars="0.0800",
            no_ask_dollars="0.9300",
            floor_strike=374.5,
            custom_strike={"football_player": "maye-id", "football_team": "ne-id"},
        ),
        _market(
            ticker="KXNFLMVP-26-MAYE",
            event_ticker="KXNFLMVP-26",
            title="Drake Maye",
            yes_sub_title="Drake Maye",
            yes_ask_dollars="0.1000",
        ),
        _market(
            ticker="KXNFL1HSPREAD-26DEC21NEKC-NE3",
            event_ticker="KXNFL1HSPREAD-26DEC21NEKC",
            title="New England wins by over 2.5 points?",
            yes_sub_title="New England wins by over 2.5 points",
            floor_strike=2.5,
            yes_ask_dollars="0.5000",
        ),
        _market(
            ticker="KXNFLGAME-26DEC16SFKC-SF",
            event_ticker="KXNFLGAME-26DEC16SFKC",
            title="San Francisco wins",
            yes_sub_title="San Francisco",
            occurrence_datetime="2026-12-16T01:00:00Z",
            yes_ask_dollars="0.5500",
        ),
    ]


def test_line_series_are_team_lines_and_props_only() -> None:
    series = set(kx.line_series())
    assert {"KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL", "KXNFLPASSYDS", "KXNFLRSHYDS", "KXNFLRECYDS"} <= series
    assert "KXNFL1H" not in series
    assert "KXNFL1HSPREAD" not in series
    assert "KXNFLPASSYDSPROT" not in series
    assert "KXNFLSEASONRUSHYDS" not in series
    assert "KXNFLMVP" not in series
    assert "KXNFLANYTD" not in series


def test_build_game_snapshots_splits_team_lines_and_props() -> None:
    props_games, team_games = kx.build_game_snapshots(_board(), now=NOW)
    assert [game["event_id"] for game in team_games] == [GAME]
    assert [game["event_id"] for game in props_games] == [GAME]

    team = team_games[0]
    assert team["name"] == "New England vs Kansas City"
    assert team["scheduled"] == "2026-12-22T04:15:00Z"
    markets = team["team_markets"]
    assert [row["name"] for row in markets["moneyline"]] == ["New England", "Kansas City"]
    assert markets["moneyline"][0]["american"] == 203
    assert markets["moneyline"][0]["line"] is None
    assert markets["moneyline"][0]["competitor_id"] == "ne-id"
    assert markets["moneyline"][0]["stake"] == pytest.approx(13.86)

    spread = {row["name"]: row for row in markets["spread"]}
    assert set(spread) == {"New England", "Kansas City"}
    assert spread["New England"]["line"] == -7.5
    assert spread["Kansas City"]["line"] == 7.5
    assert spread["New England"]["american"] == 108

    total = {row["name"]: row for row in markets["total"]}
    assert set(total) == {"Over 45.5", "Under 45.5"}
    assert total["Over 45.5"]["line"] == 45.5

    props = props_games[0]["props"]
    assert len(props) == 2
    main = next(row for row in props if row["is_main"])
    alt = next(row for row in props if not row["is_main"])
    assert main["player"] == "Drake Maye"
    assert main["stat"] == "passing_yards"
    assert main["line"] == 274.5
    assert main["sub_type"] == "passing_yards"
    assert main["market_id"] == "KXNFLPASSYDS-26DEC21NEKC-NEMAYE10-275"
    assert main["over"]["american"] == 150
    assert main["under"]["american"] == -163
    assert alt["line"] == 374.5


def test_write_snapshots_writes_props_and_team(tmp_path) -> None:
    props_games, team_games = kx.build_game_snapshots(_board(), now=NOW)
    props_path = str(tmp_path / "kalshi_nfl_props.json")
    written_props, written_team = kx.write_snapshots(
        props_games, team_games, props_path=props_path
    )
    assert written_props.endswith("_props.parquet")
    assert written_team.endswith("_team.parquet")
    props_payload = read_snapshot(written_props)
    team_payload = read_snapshot(written_team)
    assert props_payload["source"] == "kalshi"
    assert props_payload["league"] == "nfl"
    assert props_payload["snapshot_kind"] == "props"
    assert team_payload["snapshot_kind"] == "team"
    assert props_payload["games"][0]["props"][0]["player"] == "Drake Maye"
    assert "moneyline" in team_payload["games"][0]["team_markets"]
