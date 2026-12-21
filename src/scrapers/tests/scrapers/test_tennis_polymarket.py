"""Polymarket tennis scraper: match filtering, classification, and parquet snapshots."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.scrapers.snapshot_io import read_snapshot
from src.scrapers.tennis import tennis_polymarket as pm


def _row(**overrides):
    base = {
        "game_start_et": "2026-12-21 10:00",
        "game": "Jie Cui vs Kasidit Samrej",
        "market_type": "moneyline",
        "period": "MATCH",
        "sports_market_type": "moneyline",
        "player": "",
        "stat": "",
        "outcome": "Jie Cui",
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
        "question": "Nonthaburi 4: Jie Cui vs Kasidit Samrej",
        "market_slug": "cui-samrej-ml",
        "event_slug": "atp-cui-samrej-2026-12-13",
        "condition_id": "0xabc",
        "token_id": "111",
        "tour": "ATP",
        "tournament": "Nonthaburi 4",
        "unit": "",
    }
    base.update(overrides)
    return base


def test_module_imports() -> None:
    assert pm.LEAGUE == "tennis"


def test_classify_match_lines() -> None:
    assert (
        pm.classify(
            {
                "sportsMarketType": "moneyline",
                "question": "Nonthaburi 4: Jie Cui vs Kasidit Samrej",
                "outcomes": '["Jie Cui", "Kasidit Samrej"]',
            }
        )
        == "moneyline"
    )
    assert (
        pm.classify(
            {
                "sportsMarketType": "tennis_set_handicap",
                "question": "Set Handicap: Jie Cui (-1.5) vs Kasidit Samrej (+1.5)",
            }
        )
        == "spread"
    )
    assert (
        pm.classify(
            {
                "sportsMarketType": "tennis_game_handicap",
                "question": "Game Spread: Jie Cui (-1.5) vs Kasidit Samrej (+1.5)",
            }
        )
        == "spread"
    )
    assert (
        pm.classify(
            {
                "sportsMarketType": "tennis_match_totals",
                "question": "Cui vs. Samrej: Match O/U 21.5",
                "outcomes": '["Over", "Under"]',
            }
        )
        == "total"
    )
    assert (
        pm.classify(
            {
                "sportsMarketType": "tennis_set_totals",
                "question": "Jie Cui vs. Kasidit Samrej: Total Sets O/U 2.5",
                "outcomes": '["Over 2.5", "Under 2.5"]',
            }
        )
        == "total"
    )


def test_classify_skips_completed_match_and_set_winners() -> None:
    assert (
        pm.classify(
            {
                "sportsMarketType": "tennis_completed_match",
                "question": "Completed Match: Jie Cui vs Kasidit Samrej",
                "outcomes": '["Yes", "No"]',
            }
        )
        == "other"
    )
    assert (
        pm.classify(
            {
                "sportsMarketType": "tennis_first_set_winner",
                "question": "Set 1 Winner: Jie Cui vs Kasidit Samrej",
                "outcomes": '["Jie Cui", "Kasidit Samrej"]',
            }
        )
        == "other"
    )


def test_retirement_future_is_not_a_match() -> None:
    future = {
        "title": "Will Novak Djokovic announce his retirement by...?",
        "markets": [{"sportsMarketType": None, "gameStartTime": None, "question": "Will Novak retire?"}],
    }
    match = {
        "title": "UTR: Achyuth Binu vs. Charles Pettinelli",
        "markets": [
            {
                "sportsMarketType": "moneyline",
                "gameStartTime": "2026-12-20 14:30:00+00",
                "question": "UTR: Achyuth Binu vs. Charles Pettinelli",
            }
        ],
    }
    assert pm.is_game_event(future) is False
    assert pm.is_game_event(match) is True


def test_match_title_strips_tournament_prefix() -> None:
    assert pm.game_title("UTR: Achyuth Binu vs. Charles Pettinelli") == (
        "Achyuth Binu vs. Charles Pettinelli"
    )
    assert pm.game_title("M15 Fayetteville, AR: Luigi Valletta vs Nathan Cox") == (
        "Luigi Valletta vs Nathan Cox"
    )


def test_save_writes_props_and_team_in_different_folders(tmp_path: Path) -> None:
    rows = [
        _row(),
        _row(outcome="Kasidit Samrej", american_odds="-130"),
        _row(
            market_type="spread",
            sports_market_type="tennis_set_handicap",
            outcome="Jie Cui",
            line=-1.5,
            question="Set Handicap: Jie Cui (-1.5) vs Kasidit Samrej (+1.5)",
            unit="sets",
        ),
        _row(
            market_type="total",
            sports_market_type="tennis_match_totals",
            outcome="Over",
            line=21.5,
            question="Cui vs. Samrej: Match O/U 21.5",
            unit="games",
        ),
        _row(
            market_type="player_prop",
            player="Jie Cui",
            stat="Aces",
            outcome="Over",
            line=8.5,
            question="Jie Cui: Aces O/U 8.5",
        ),
        _row(
            market_type="player_prop",
            player="Jie Cui",
            stat="Aces",
            outcome="Under",
            line=8.5,
            american_odds="-130",
            question="Jie Cui: Aces O/U 8.5",
        ),
    ]

    written = pm.save(rows, str(tmp_path))
    props_path = Path(written["props"])
    team_path = Path(written["team"])

    assert props_path.parent == tmp_path / "props"
    assert team_path.parent == tmp_path / "team"
    props_payload = read_snapshot(props_path)
    team_payload = read_snapshot(team_path)
    assert props_payload["league"] == "tennis"
    assert props_payload["games"][0]["props"][0]["stat"] == "aces"
    assert "moneyline" in team_payload["games"][0]["team_markets"]
    assert team_payload["games"][0]["name"] == "Jie Cui vs Kasidit Samrej"


def test_build_snapshots_publishes_set_unit_markets_under_set_names() -> None:
    rows = [
        _row(),
        _row(outcome="Kasidit Samrej", american_odds="-130"),
        _row(
            market_type="spread",
            sports_market_type="tennis_set_handicap",
            outcome="Jie Cui",
            line=-1.5,
            question="Set Handicap: Jie Cui (-1.5) vs Kasidit Samrej (+1.5)",
            unit="sets",
        ),
        _row(
            market_type="total",
            sports_market_type="tennis_set_totals",
            outcome="Over",
            line=2.5,
            question="Cui vs. Samrej: Total Sets O/U 2.5",
            unit="sets",
        ),
        _row(
            market_type="spread",
            sports_market_type="tennis_game_handicap",
            outcome="Jie Cui",
            line=-3.5,
            question="Game Handicap: Jie Cui (-3.5) vs Kasidit Samrej (+3.5)",
            unit="games",
        ),
        _row(
            market_type="total",
            sports_market_type="tennis_match_totals",
            outcome="Over",
            line=21.5,
            question="Cui vs. Samrej: Match O/U 21.5",
            unit="games",
        ),
    ]

    _props, team_games = pm.build_snapshots(rows)
    markets = team_games[0]["team_markets"]
    assert "set_spread" in markets
    assert "total_sets" in markets
    assert "spread" in markets
    assert "total" in markets
    assert markets["spread"][0]["line"] == -3.5
    assert markets["total"][0]["line"] == 21.5
    assert markets["set_spread"][0]["unit"] == "sets"
    assert markets["total_sets"][0]["unit"] == "sets"


def test_api_key_comes_from_repo_root_env(monkeypatch: pytest.MonkeyPatch) -> None:
    env_path = Path(pm.repo_dotenv_path())
    assert env_path == Path(pm._ROOT) / ".env"
    monkeypatch.setenv("POLYMARKET_API_KEY", "'test-polymarket-key'")
    assert pm.api_key() == "test-polymarket-key"


def test_output_dir_uses_runner_props_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    props_dir = tmp_path / "data" / "props" / "polymarket" / "tennis" / "props"
    monkeypatch.setenv("POLYMARKET_OUTPUT_DIR", str(props_dir))
    assert Path(pm.resolve_outdir()) == props_dir.parent
