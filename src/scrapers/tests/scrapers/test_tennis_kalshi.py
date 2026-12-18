"""Kalshi tennis snapshots: match lines and player props only."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from src.scrapers.snapshot_io import read_snapshot
from src.scrapers.tennis import tennis_kalshi as kx

NOW = datetime(2026, 12, 17, 18, 0, tzinfo=timezone.utc)
GAME = "26DEC18GULGAD"


def _market(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "ticker": "KXATPCHALLENGERMATCH-26DEC18GULGAD-GUL",
        "event_ticker": "KXATPCHALLENGERMATCH-26DEC18GULGAD",
        "title": "Svyatoslav Gulin wins",
        "yes_sub_title": "Svyatoslav Gulin",
        "no_sub_title": "Svyatoslav Gulin",
        "yes_bid_dollars": "0.4000",
        "yes_ask_dollars": "0.4400",
        "no_bid_dollars": "0.5600",
        "no_ask_dollars": "0.6000",
        "yes_ask_size_fp": "20.00",
        "no_ask_size_fp": "10.00",
        "custom_strike": {"tennis_competitor": "gulin-id"},
        "occurrence_datetime": "2026-12-18T13:10:00Z",
        "status": "active",
        "floor_strike": None,
    }
    base.update(overrides)
    return base


def _board() -> list[dict[str, Any]]:
    return [
        _market(),
        _market(
            ticker="KXATPCHALLENGERMATCH-26DEC18GULGAD-GAD",
            title="Buvaysar Gadamauri wins",
            yes_sub_title="Buvaysar Gadamauri",
            yes_ask_dollars="0.6000",
            custom_strike={"tennis_competitor": "gadamauri-id"},
        ),
        _market(
            ticker="KXATPGSPREAD-26DEC18GULGAD-GUL4",
            event_ticker="KXATPGSPREAD-26DEC18GULGAD",
            title="Will Svyatoslav Gulin win at least 3.5 more games than Buvaysar Gadamauri?",
            yes_sub_title="Svyatoslav Gulin",
            yes_ask_dollars="0.4800",
            no_ask_dollars="0.5400",
            floor_strike=3.5,
            custom_strike={"tennis_competitor": "gulin-id"},
        ),
        _market(
            ticker="KXATPGSPREAD-26DEC18GULGAD-GUL8",
            event_ticker="KXATPGSPREAD-26DEC18GULGAD",
            title="Will Svyatoslav Gulin win at least 7.5 more games than Buvaysar Gadamauri?",
            yes_ask_dollars="0.0800",
            no_ask_dollars="0.9300",
            floor_strike=7.5,
        ),
        _market(
            ticker="KXATPGTOTAL-26DEC18GULGAD-23",
            event_ticker="KXATPGTOTAL-26DEC18GULGAD",
            title="Over 22.5 games",
            yes_sub_title="Over 22.5 games",
            yes_ask_dollars="0.5100",
            no_ask_dollars="0.5100",
            floor_strike=22.5,
            custom_strike=None,
        ),
        _market(
            ticker="KXATPSSPREAD-26DEC18GULGAD-GUL2",
            event_ticker="KXATPSSPREAD-26DEC18GULGAD",
            title="Will Svyatoslav Gulin win at least 1.5 more sets than Buvaysar Gadamauri?",
            yes_ask_dollars="0.4700",
            no_ask_dollars="0.5500",
            floor_strike=1.5,
            custom_strike={"tennis_competitor": "gulin-id"},
        ),
        _market(
            ticker="KXATPTOTALSETS-26DEC18GULGAD-3",
            event_ticker="KXATPTOTALSETS-26DEC18GULGAD",
            title="Over 2.5 sets",
            yes_sub_title="Over 2.5 sets",
            yes_ask_dollars="0.4000",
            no_ask_dollars="0.6200",
            floor_strike=2.5,
            custom_strike=None,
        ),
        _market(
            ticker="KXATPACES-26DEC18GULGAD-GUL-8",
            event_ticker="KXATPACES-26DEC18GULGAD",
            title="Svyatoslav Gulin: 8+",
            yes_sub_title="Svyatoslav Gulin: 8+",
            yes_ask_dollars="0.4500",
            no_ask_dollars="0.5700",
            floor_strike=7.5,
            custom_strike={"tennis_competitor": "gulin-id"},
        ),
        _market(
            ticker="KXATPACES-26DEC18GULGAD-GUL-12",
            event_ticker="KXATPACES-26DEC18GULGAD",
            title="Svyatoslav Gulin: 12+",
            yes_sub_title="Svyatoslav Gulin: 12+",
            yes_ask_dollars="0.1200",
            no_ask_dollars="0.8900",
            floor_strike=11.5,
        ),
        _market(
            ticker="KXATP-27AO-ALC",
            event_ticker="KXATP-27AO",
            title="Carlos Alcaraz",
            yes_sub_title="Carlos Alcaraz",
            yes_ask_dollars="0.2000",
        ),
        _market(
            ticker="KXATPSETWINNER-26DEC18GULGAD-GUL",
            event_ticker="KXATPSETWINNER-26DEC18GULGAD",
            title="Svyatoslav Gulin wins set 1",
            yes_sub_title="Svyatoslav Gulin",
            yes_ask_dollars="0.5200",
        ),
        _market(
            ticker="KXATPCHALLENGERMATCH-26DEC16OLDNEW-OLD",
            event_ticker="KXATPCHALLENGERMATCH-26DEC16OLDNEW",
            title="Old Player wins",
            yes_sub_title="Old Player",
            occurrence_datetime="2026-12-16T12:00:00Z",
            yes_ask_dollars="0.5000",
        ),
    ]


def test_line_series_are_match_lines_and_props_only() -> None:
    series = set(kx.line_series())
    assert {
        "KXATPMATCH",
        "KXWTAMATCH",
        "KXATPCHALLENGERMATCH",
        "KXITFWMATCH",
        "KXATPGSPREAD",
        "KXATPGTOTAL",
        "KXWTAGTOTAL",
        "KXATPACES",
        "KXWTAACES",
        "KXATPSSPREAD",
        "KXATPTOTALSETS",
    } <= series
    assert "KXATP" not in series
    assert "KXWTA" not in series
    assert "KXATPSETWINNER" not in series
    assert "KXATPS1GWINNER" not in series
    assert "KXPICKLEBALLMATCH" not in series
    assert "KXATPFINALS" not in series


def test_build_game_snapshots_splits_match_lines_and_props() -> None:
    props_games, team_games = kx.build_game_snapshots(_board(), now=NOW)
    assert [game["event_id"] for game in team_games] == [GAME]
    assert [game["event_id"] for game in props_games] == [GAME]

    team = team_games[0]
    assert team["name"] == "Svyatoslav Gulin vs Buvaysar Gadamauri"
    markets = team["team_markets"]
    assert [row["name"] for row in markets["moneyline"]] == [
        "Svyatoslav Gulin",
        "Buvaysar Gadamauri",
    ]
    assert markets["moneyline"][0]["competitor_id"] == "gulin-id"
    assert markets["moneyline"][0]["line"] is None

    spread = {row["name"]: row for row in markets["spread"]}
    assert spread["Svyatoslav Gulin"]["line"] == -3.5
    assert spread["Buvaysar Gadamauri"]["line"] == 3.5

    total = {row["name"]: row for row in markets["total"]}
    assert total["Over 22.5"]["line"] == 22.5
    assert total["Under 22.5"]["line"] == 22.5

    set_spread = {row["name"]: row for row in markets["set_spread"]}
    assert set_spread["Svyatoslav Gulin"]["line"] == -1.5
    assert markets["total_sets"][0]["line"] == 2.5

    props = props_games[0]["props"]
    assert len(props) == 2
    main = next(row for row in props if row["is_main"])
    alt = next(row for row in props if not row["is_main"])
    assert main["player"] == "Svyatoslav Gulin"
    assert main["stat"] == "aces"
    assert main["line"] == 7.5
    assert main["is_main"] is True
    assert alt["line"] == 11.5


def test_write_snapshots_writes_props_and_team(tmp_path) -> None:
    props_games, team_games = kx.build_game_snapshots(_board(), now=NOW)
    props_path = str(tmp_path / "kalshi_tennis_props.json")
    written_props, written_team = kx.write_snapshots(
        props_games, team_games, props_path=props_path
    )
    assert written_props.endswith("_props.parquet")
    assert written_team.endswith("_team.parquet")
    props_payload = read_snapshot(written_props)
    team_payload = read_snapshot(written_team)
    assert props_payload["source"] == "kalshi"
    assert props_payload["league"] == "tennis"
    assert props_payload["snapshot_kind"] == "props"
    assert team_payload["snapshot_kind"] == "team"
    assert props_payload["games"][0]["props"][0]["stat"] == "aces"
    assert "moneyline" in team_payload["games"][0]["team_markets"]
    assert "set_spread" in team_payload["games"][0]["team_markets"]
