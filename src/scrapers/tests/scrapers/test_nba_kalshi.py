"""Kalshi NBA snapshots: full-game team lines and player props only."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from src.scrapers.nba import nba_kalshi as kx
from src.scrapers.snapshot_io import read_snapshot

NOW = datetime(2026, 12, 16, 20, 0, tzinfo=timezone.utc)
GAME = "26DEC21PHXMIN"


def _market(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "ticker": "KXNBAGAME-26DEC21PHXMIN-PHX",
        "event_ticker": "KXNBAGAME-26DEC21PHXMIN",
        "title": "Phoenix wins",
        "yes_sub_title": "Phoenix",
        "no_sub_title": "Phoenix",
        "yes_bid_dollars": "0.2700",
        "yes_ask_dollars": "0.3300",
        "no_bid_dollars": "0.6700",
        "no_ask_dollars": "0.7300",
        "yes_ask_size_fp": "42.00",
        "no_ask_size_fp": "10.00",
        "custom_strike": {"basketball_team": "phx-id"},
        "occurrence_datetime": "2026-12-22T04:00:00Z",
        "status": "active",
        "floor_strike": None,
    }
    base.update(overrides)
    return base


def _board() -> list[dict[str, Any]]:
    return [
        _market(),
        _market(
            ticker="KXNBAGAME-26DEC21PHXMIN-MIN",
            yes_sub_title="Minnesota",
            title="Minnesota wins",
            yes_ask_dollars="0.7000",
            yes_bid_dollars="0.6500",
            yes_ask_size_fp="8.00",
            custom_strike={"basketball_team": "min-id"},
        ),
        _market(
            ticker="KXNBASPREAD-26DEC21PHXMIN-PHX8",
            event_ticker="KXNBASPREAD-26DEC21PHXMIN",
            title="Phoenix wins by over 7.5 points",
            yes_sub_title="Phoenix wins by over 7.5 points",
            yes_ask_dollars="0.4800",
            no_ask_dollars="0.5400",
            yes_ask_size_fp="20.00",
            no_ask_size_fp="15.00",
            floor_strike=7.5,
            custom_strike={"basketball_team": "phx-id"},
        ),
        _market(
            ticker="KXNBASPREAD-26DEC21PHXMIN-PHX21",
            event_ticker="KXNBASPREAD-26DEC21PHXMIN",
            title="Phoenix wins by over 20.5 points",
            yes_sub_title="Phoenix wins by over 20.5 points",
            yes_ask_dollars="0.0500",
            no_ask_dollars="0.9600",
            floor_strike=20.5,
        ),
        _market(
            ticker="KXNBATOTAL-26DEC21PHXMIN-220",
            event_ticker="KXNBATOTAL-26DEC21PHXMIN",
            title="Full Game: Over 220.5 points scored",
            yes_sub_title="Over 220.5 points",
            yes_ask_dollars="0.5100",
            no_ask_dollars="0.5100",
            yes_ask_size_fp="100.00",
            no_ask_size_fp="90.00",
            floor_strike=220.5,
            custom_strike=None,
        ),
        _market(
            ticker="KXNBATOTAL-26DEC21PHXMIN-250",
            event_ticker="KXNBATOTAL-26DEC21PHXMIN",
            title="Full Game: Over 250.5 points scored",
            yes_sub_title="Over 250.5 points",
            yes_ask_dollars="0.0400",
            no_ask_dollars="0.9700",
            floor_strike=250.5,
            custom_strike=None,
        ),
        _market(
            ticker="KXNBAPTS-26DEC21PHXMIN-BOOKER-30",
            event_ticker="KXNBAPTS-26DEC21PHXMIN",
            title="Devin Booker: 30+ points",
            yes_sub_title="Devin Booker: 30+",
            yes_ask_dollars="0.4000",
            no_ask_dollars="0.6200",
            yes_ask_size_fp="12.00",
            no_ask_size_fp="9.00",
            floor_strike=29.5,
            custom_strike={"basketball_player": "booker-id", "basketball_team": "phx-id"},
        ),
        _market(
            ticker="KXNBAPTS-26DEC21PHXMIN-BOOKER-40",
            event_ticker="KXNBAPTS-26DEC21PHXMIN",
            title="Devin Booker: 40+ points",
            yes_sub_title="Devin Booker: 40+",
            yes_ask_dollars="0.0800",
            no_ask_dollars="0.9300",
            floor_strike=39.5,
            custom_strike={"basketball_player": "booker-id", "basketball_team": "phx-id"},
        ),
        _market(
            ticker="KXNBAMVP-26-BOOKER",
            event_ticker="KXNBAMVP-26",
            title="Devin Booker",
            yes_sub_title="Devin Booker",
            yes_ask_dollars="0.1000",
        ),
        _market(
            ticker="KXNBAGAME-26DEC16LALMIN-LAL",
            event_ticker="KXNBAGAME-26DEC16LALMIN",
            title="Los Angeles L wins",
            yes_sub_title="Los Angeles L",
            occurrence_datetime="2026-12-16T01:00:00Z",
            yes_ask_dollars="0.5500",
        ),
    ]


def test_line_series_are_team_lines_and_props_only() -> None:
    series = set(kx.line_series())
    assert "KXNBAGAME" in series
    assert "KXNBASPREAD" in series
    assert "KXNBATOTAL" in series
    assert "KXNBAPTS" in series
    assert "KXNBAREB" in series
    assert "KXNBAAST" in series
    assert "KXNBA3PT" in series
    assert "KXNBAMVP" not in series
    assert "KXNBA1H" not in series
    assert "KXNBAPLAYOFF" not in series


def test_build_game_snapshots_splits_team_lines_and_props() -> None:
    props_games, team_games = kx.build_game_snapshots(_board(), now=NOW)
    assert [game["event_id"] for game in team_games] == [GAME]
    assert [game["event_id"] for game in props_games] == [GAME]

    team = team_games[0]
    assert team["name"] == "Phoenix vs Minnesota"
    assert team["scheduled"] == "2026-12-22T04:00:00Z"
    markets = team["team_markets"]
    assert [row["name"] for row in markets["moneyline"]] == ["Phoenix", "Minnesota"]
    assert markets["moneyline"][0]["american"] == 203
    assert markets["moneyline"][0]["ask"] == pytest.approx(0.33)
    assert markets["moneyline"][0]["line"] is None
    assert markets["moneyline"][0]["competitor_id"] == "phx-id"
    assert markets["moneyline"][0]["stake"] == pytest.approx(13.86)

    spread = {row["name"]: row for row in markets["spread"]}
    assert set(spread) == {"Phoenix", "Minnesota"}
    assert spread["Phoenix"]["line"] == -7.5
    assert spread["Minnesota"]["line"] == 7.5
    assert spread["Phoenix"]["american"] == 108

    total = {row["name"]: row for row in markets["total"]}
    assert set(total) == {"Over 220.5", "Under 220.5"}
    assert total["Over 220.5"]["line"] == 220.5
    assert "orderbook" not in team
    assert "recent_trades" not in team

    props = props_games[0]["props"]
    assert len(props) == 2
    main = next(row for row in props if row["is_main"])
    alt = next(row for row in props if not row["is_main"])
    assert main["player"] == "Devin Booker"
    assert main["stat"] == "points"
    assert main["line"] == 29.5
    assert main["sub_type"] == "points"
    assert main["market_id"] == "KXNBAPTS-26DEC21PHXMIN-BOOKER-30"
    assert main["over"]["american"] == 150
    assert main["over"]["ask"] == pytest.approx(0.4)
    assert main["under"]["american"] == -163
    assert alt["line"] == 39.5


def test_credentials_come_from_repo_root_env(monkeypatch: pytest.MonkeyPatch) -> None:
    env_path = Path(kx.repo_dotenv_path())
    assert env_path == Path(kx._ROOT) / ".env"
    assert env_path.parent != Path(kx.__file__).resolve().parent

    key = ed25519.Ed25519PrivateKey.generate()
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    monkeypatch.setenv("KALSHI_API_KEY_ID", "test-key-id")
    monkeypatch.setenv("KALSHI_PRIVATE_KEY", pem)

    key_id, private_key = kx.credentials()
    assert key_id == "test-key-id"
    assert private_key == pem.strip()
    client = kx._signed_client()
    assert client is not None
    assert client.key_id == "test-key-id"


def test_signed_client_skips_missing_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KALSHI_API_KEY_ID", "")
    monkeypatch.setenv("KALSHI_PRIVATE_KEY", "")
    assert kx._signed_client() is None


def test_write_snapshots_writes_props_and_team(tmp_path) -> None:
    props_games, team_games = kx.build_game_snapshots(_board(), now=NOW)
    props_path = str(tmp_path / "kalshi_nba_props.json")
    written_props, written_team = kx.write_snapshots(
        props_games, team_games, props_path=props_path
    )
    assert written_props.endswith("_props.parquet")
    assert written_team.endswith("_team.parquet")
    props_payload = read_snapshot(written_props)
    team_payload = read_snapshot(written_team)
    assert props_payload["source"] == "kalshi"
    assert props_payload["league"] == "nba"
    assert props_payload["snapshot_kind"] == "props"
    assert team_payload["snapshot_kind"] == "team"
    assert props_payload["games"][0]["props"][0]["player"] == "Devin Booker"
    assert "moneyline" in team_payload["games"][0]["team_markets"]
