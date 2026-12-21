"""Polymarket NFL scraper: game filtering, props parsing, and parquet snapshots."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.scrapers.nfl import nfl_polymarket as pm
from src.scrapers.snapshot_io import read_snapshot


def _row(**overrides):
    base = {
        "game_start_et": "2026-12-20 16:05",
        "game": "Jets vs. Cardinals",
        "market_type": "moneyline",
        "period": "FG",
        "sports_market_type": "moneyline",
        "player": "",
        "stat": "",
        "outcome": "Jets",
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
        "question": "Jets vs. Cardinals",
        "market_slug": "jets-cardinals-ml",
        "event_slug": "nfl-nyj-ari-2026-12-20",
        "condition_id": "0xabc",
        "token_id": "111",
    }
    base.update(overrides)
    return base


def test_classify_full_game_and_player_markets() -> None:
    assert pm.classify({"sportsMarketType": "moneyline", "question": "Jets vs. Cardinals"}) == "moneyline"
    assert pm.classify({"sportsMarketType": "spreads", "question": "Spread: Jets (-1.5)"}) == "spread"
    assert pm.classify({"sportsMarketType": "totals", "question": "Jets vs. Cardinals: O/U 24.5"}) == "total"
    assert (
        pm.classify(
            {
                "sportsMarketType": "passing_yards",
                "question": "Geno Smith: Passing Yards O/U 124.5",
            }
        )
        == "player_prop"
    )
    assert (
        pm.classify(
            {
                "sportsMarketType": "anytime_touchdowns",
                "question": "Breece Hall: Anytime Touchdown",
            }
        )
        == "player_prop"
    )


def test_classify_skips_team_touchdowns_and_exact_margin() -> None:
    assert (
        pm.classify(
            {
                "sportsMarketType": "team_touchdowns",
                "question": "Jets Total Touchdowns: O/U 2.5",
                "outcomes": '["Over", "Under"]',
            }
        )
        == "other"
    )
    assert (
        pm.classify(
            {
                "sportsMarketType": "exact_margin",
                "question": "Exact Margin: Jets by 1-6",
                "outcomes": '["Yes", "No"]',
            }
        )
        == "other"
    )


def test_parse_prop_reads_ou_anytime_and_milestone() -> None:
    assert pm.parse_prop("Geno Smith: Passing Yards O/U 124.5") == (
        "Geno Smith",
        "Passing Yards",
        124.5,
    )
    player, stat, line = pm.parse_prop("Breece Hall: Anytime Touchdown")
    assert player == "Breece Hall"
    assert "touchdown" in stat.lower()
    assert line is None
    player, stat, line = pm.parse_prop("Breece Hall: 2+ Touchdowns")
    assert player == "Breece Hall"
    assert line == 2.0


def test_season_series_is_not_a_game_event() -> None:
    series = {
        "title": "Pro Football: Rams vs. Seahawks Season Series Winner",
        "markets": [
            {
                "sportsMarketType": "moneyline",
                "gameStartTime": None,
                "question": "Will the Rams win the season series against the Seahawks?",
            }
        ],
    }
    game = {
        "title": "Jets vs. Cardinals",
        "markets": [
            {
                "sportsMarketType": "moneyline",
                "gameStartTime": "2026-12-20 21:05:00+00",
                "question": "Jets vs. Cardinals",
            }
        ],
    }
    assert pm.is_game_event(series) is False
    assert pm.is_game_event(game) is True


def test_player_props_event_shares_the_game_key() -> None:
    assert pm.game_event_key("nfl-nyj-ari-2026-12-20-player-props") == "nfl-nyj-ari-2026-12-20"
    assert pm.game_title("Jets vs. Cardinals - Player Props") == "Jets vs. Cardinals"


def test_save_writes_props_and_team_in_different_folders(tmp_path: Path) -> None:
    rows = [
        _row(),
        _row(market_type="spread", outcome="Jets", line=-1.5, question="Spread: Jets (-1.5)"),
        _row(market_type="total", outcome="Over", line=24.5, question="O/U 24.5"),
        _row(
            market_type="player_prop",
            player="Geno Smith",
            stat="Passing Yards",
            outcome="Over",
            line=124.5,
            question="Geno Smith: Passing Yards O/U 124.5",
            event_slug="nfl-nyj-ari-2026-12-20-player-props",
            game="Jets vs. Cardinals - Player Props",
        ),
        _row(
            market_type="player_prop",
            player="Geno Smith",
            stat="Passing Yards",
            outcome="Under",
            line=124.5,
            american_odds="-130",
            question="Geno Smith: Passing Yards O/U 124.5",
            event_slug="nfl-nyj-ari-2026-12-20-player-props",
            game="Jets vs. Cardinals - Player Props",
        ),
        _row(
            market_type="player_prop",
            player="Breece Hall",
            stat="Anytime Touchdown",
            outcome="Yes",
            line=None,
            question="Breece Hall: Anytime Touchdown",
            event_slug="nfl-nyj-ari-2026-12-20-player-props",
            game="Jets vs. Cardinals - Player Props",
        ),
        _row(
            market_type="player_prop",
            player="Breece Hall",
            stat="Anytime Touchdown",
            outcome="No",
            line=None,
            american_odds="-200",
            question="Breece Hall: Anytime Touchdown",
            event_slug="nfl-nyj-ari-2026-12-20-player-props",
            game="Jets vs. Cardinals - Player Props",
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
    assert props_payload["league"] == "nfl"
    assert props_payload["snapshot_kind"] == "props"
    assert team_payload["snapshot_kind"] == "team"
    stats = {prop["stat"] for prop in props_payload["games"][0]["props"]}
    assert "passing_yards" in stats
    assert "touchdowns" in stats
    td = next(prop for prop in props_payload["games"][0]["props"] if prop["stat"] == "touchdowns")
    assert td["line"] == 0.5
    assert td["over"]["american"] == 113
    assert "moneyline" in team_payload["games"][0]["team_markets"]
    assert props_payload["games"][0]["event_id"] == "nfl-nyj-ari-2026-12-20"


def test_period_markets_stay_out_of_snapshots() -> None:
    rows = [
        _row(),
        _row(
            market_type="moneyline",
            period="1H",
            sports_market_type="first_half_moneyline",
            question="Jets vs. Cardinals: 1H Moneyline",
        ),
        _row(
            market_type="player_prop",
            player="Geno Smith",
            stat="Passing Yards",
            outcome="Over",
            line=124.5,
        ),
        _row(
            market_type="player_prop",
            player="Geno Smith",
            stat="Passing Yards",
            outcome="Under",
            line=124.5,
        ),
    ]
    props_games, team_games = pm.build_snapshots(rows)
    assert len(team_games[0]["team_markets"]["moneyline"]) == 1
    assert props_games[0]["props"][0]["stat"] == "passing_yards"


def test_api_key_comes_from_repo_root_env(monkeypatch: pytest.MonkeyPatch) -> None:
    env_path = Path(pm.repo_dotenv_path())
    assert env_path == Path(pm._ROOT) / ".env"
    monkeypatch.setenv("POLYMARKET_API_KEY", "'test-polymarket-key'")
    assert pm.api_key() == "test-polymarket-key"


def test_output_dir_uses_runner_props_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    props_dir = tmp_path / "data" / "props" / "polymarket" / "nfl" / "props"
    monkeypatch.setenv("POLYMARKET_OUTPUT_DIR", str(props_dir))
    monkeypatch.delenv("POLYMARKET_NFL_OUTPUT_DIR", raising=False)
    assert Path(pm.resolve_outdir()) == props_dir.parent
