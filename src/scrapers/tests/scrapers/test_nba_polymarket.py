"""Polymarket NBA scraper: split props/team snapshots and repo-root API key."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.scrapers.nba import nba_polymarket as pm
from src.scrapers.snapshot_io import read_snapshot


def _row(**overrides):
    base = {
        "game_start_et": "2026-12-21 19:00",
        "game": "Suns vs Timberwolves",
        "market_type": "moneyline",
        "period": "FG",
        "sports_market_type": "moneyline",
        "player": "",
        "stat": "",
        "outcome": "Suns",
        "line": None,
        "bid": 0.45,
        "ask": 0.47,
        "mid": 0.46,
        "last_price": 0.46,
        "implied_prob": 0.46,
        "american_odds": "+113",
        "bid_size": 10,
        "ask_size": 12,
        "liquidity": 1000,
        "volume": 2000,
        "question": "Suns vs. Timberwolves",
        "market_slug": "suns-wolves-ml",
        "event_slug": "suns-wolves",
        "condition_id": "0xabc",
        "token_id": "111",
    }
    base.update(overrides)
    return base


def test_save_writes_props_and_team_in_different_folders(tmp_path: Path) -> None:
    rows = [
        _row(),
        _row(market_type="spread", outcome="Suns", line=-4.5, question="Spread: Suns (-4.5)"),
        _row(market_type="total", outcome="Over", line=220.5, question="O/U 220.5"),
        _row(
            market_type="player_prop",
            player="Devin Booker",
            stat="Points",
            outcome="Over",
            line=29.5,
            question="Devin Booker: Points O/U 29.5",
        ),
    ]

    written = pm.save(rows, str(tmp_path))
    props_path = Path(written["props"])
    team_path = Path(written["team"])

    assert props_path.parent == tmp_path / "props"
    assert team_path.parent == tmp_path / "team"
    assert props_path.suffix == ".parquet"
    assert team_path.suffix == ".parquet"

    props_payload = read_snapshot(props_path)
    team_payload = read_snapshot(team_path)
    assert props_payload["source"] == "polymarket"
    assert props_payload["snapshot_kind"] == "props"
    assert team_payload["snapshot_kind"] == "team"
    assert props_payload["games"][0]["props"][0]["player"] == "Devin Booker"
    assert props_payload["games"][0]["props"][0]["stat"] == "points"
    assert "moneyline" in team_payload["games"][0]["team_markets"]


def test_api_key_comes_from_repo_root_env(monkeypatch: pytest.MonkeyPatch) -> None:
    env_path = Path(pm.repo_dotenv_path())
    assert env_path == Path(pm._ROOT) / ".env"
    assert env_path.parent != Path(pm.__file__).resolve().parent

    monkeypatch.setenv("POLYMARKET_API_KEY", "'test-polymarket-key'")
    assert pm.api_key() == "test-polymarket-key"


def test_apply_api_key_sets_poly_header(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POLYMARKET_API_KEY", "header-key")
    pm.apply_api_key()
    assert pm.session.headers["POLY_API_KEY"] == "header-key"


def test_apply_api_key_requires_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POLYMARKET_API_KEY", "")
    with pytest.raises(RuntimeError, match="POLYMARKET_API_KEY"):
        pm.apply_api_key()


def test_build_snapshots_maps_yes_no_props_to_over_under() -> None:
    rows = [
        _row(
            market_type="player_prop",
            player="Devin Booker",
            stat="Points",
            outcome="Yes",
            line=29.5,
            american_odds="+120",
            ask=0.45,
            implied_prob=0.45,
        ),
        _row(
            market_type="player_prop",
            player="Devin Booker",
            stat="Points",
            outcome="No",
            line=29.5,
            american_odds="-140",
            ask=0.58,
            implied_prob=0.58,
        ),
        _row(
            market_type="player_prop",
            player="Devin Booker",
            stat="3-Pointers Made",
            outcome="Yes",
            line=3.5,
            american_odds="+110",
            ask=0.48,
        ),
        _row(
            market_type="player_prop",
            player="Devin Booker",
            stat="3-Pointers Made",
            outcome="No",
            line=3.5,
            american_odds="-130",
            ask=0.55,
        ),
    ]
    props_games, team_games = pm.build_snapshots(rows)
    assert team_games == []
    stats = {prop["stat"] for prop in props_games[0]["props"]}
    assert stats == {"points", "threes"}
    points = next(prop for prop in props_games[0]["props"] if prop["stat"] == "points")
    assert points["over"]["american"] == 120
    assert points["under"]["american"] == -140
    assert points["is_main"] is True


def test_output_dir_uses_runner_props_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    props_dir = tmp_path / "data" / "props" / "polymarket" / "nba" / "props"
    monkeypatch.setenv("POLYMARKET_OUTPUT_DIR", str(props_dir))
    assert Path(pm.resolve_outdir()) == props_dir.parent


def test_period_markets_stay_out_of_snapshots() -> None:
    rows = [
        _row(),
        _row(
            market_type="moneyline",
            period="1H",
            sports_market_type="first_half_moneyline",
            question="Suns vs. Timberwolves: 1H Moneyline",
            outcome="Timberwolves",
            american_odds="-120",
        ),
        _row(
            market_type="spread",
            period="1Q",
            sports_market_type="first_quarter_spread",
            question="Spread: Suns (-2.5) 1Q",
            outcome="Suns",
            line=-2.5,
        ),
        _row(
            market_type="total",
            period="1H",
            sports_market_type="first_half_total",
            question="Suns vs. Timberwolves: 1H O/U 110.5",
            outcome="Over",
            line=110.5,
        ),
        _row(
            market_type="player_prop",
            player="Devin Booker",
            stat="Points",
            outcome="Over",
            line=29.5,
            question="Devin Booker: Points O/U 29.5",
        ),
        _row(
            market_type="player_prop",
            player="Devin Booker",
            stat="Points",
            outcome="Under",
            line=29.5,
            question="Devin Booker: Points O/U 29.5",
        ),
        _row(
            market_type="player_prop",
            period="1H",
            player="Devin Booker",
            stat="Points",
            outcome="Over",
            line=14.5,
            question="Devin Booker: 1H Points O/U 14.5",
            american_odds="+200",
        ),
    ]
    props_games, team_games = pm.build_snapshots(rows)
    assert len(team_games[0]["team_markets"]["moneyline"]) == 1
    assert "spread" not in team_games[0]["team_markets"]
    assert "total" not in team_games[0]["team_markets"]
    assert [prop["line"] for prop in props_games[0]["props"]] == [29.5]
    assert props_games[0]["props"][0]["stat"] == "points"
