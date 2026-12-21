"""Matchup odds come from scraper snapshots, not an external odds API."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from app.core.scraper_team_odds import (
    SCRAPER_BOOKS,
    games_from_payload,
    load_scraper_team_odds,
)
from app.domains.nba import odds as nba_odds


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"payload": [json.dumps(payload)]}).to_parquet(path, index=False)


def test_game_lines_become_a_book_board():
    games = games_from_payload(
        "fanduel",
        {
            "game_lines": [
                {
                    "market": "moneyline",
                    "event_name": "Dallas Mavericks @ Philadelphia 76ers",
                    "start_time": "2026-12-18T00:10:00Z",
                    "side": "Dallas Mavericks",
                    "line": None,
                    "american": 265,
                },
                {
                    "market": "moneyline",
                    "event_name": "Dallas Mavericks @ Philadelphia 76ers",
                    "start_time": "2026-12-18T00:10:00Z",
                    "side": "Philadelphia 76ers",
                    "line": None,
                    "american": -330,
                },
                {
                    "market": "spread",
                    "event_name": "Dallas Mavericks @ Philadelphia 76ers",
                    "start_time": "2026-12-18T00:10:00Z",
                    "side": "Philadelphia 76ers",
                    "line": -7.5,
                    "american": -110,
                },
                {
                    "market": "spread",
                    "event_name": "Dallas Mavericks @ Philadelphia 76ers",
                    "start_time": "2026-12-18T00:10:00Z",
                    "side": "Dallas Mavericks",
                    "line": 7.5,
                    "american": -110,
                },
                {
                    "market": "total",
                    "event_name": "Dallas Mavericks @ Philadelphia 76ers",
                    "start_time": "2026-12-18T00:10:00Z",
                    "side": "over",
                    "line": 224.5,
                    "american": -114,
                },
                {
                    "market": "total",
                    "event_name": "Dallas Mavericks @ Philadelphia 76ers",
                    "start_time": "2026-12-18T00:10:00Z",
                    "side": "under",
                    "line": 224.5,
                    "american": -106,
                },
            ]
        },
    )

    assert len(games) == 1
    game = games[0]
    assert game.sportsbook == "fanduel"
    assert game.away_abbrev == "DAL"
    assert game.home_abbrev == "PHI"
    assert game.spread_team_abbrev == "PHI"
    assert game.spread_line == -7.5
    assert game.total == 224.5
    assert game.board is not None
    assert game.board.away.moneyline == 265
    assert game.board.home.moneyline == -330
    assert game.board.home.spread is not None
    assert game.board.home.spread.line == -7.5
    assert game.board.away.total is not None
    assert game.board.away.total.line == 224.5


def test_short_team_labels_from_draftkings():
    games = games_from_payload(
        "draftkings",
        {
            "game_lines": [
                {
                    "market": "spread",
                    "event_name": "DAL Mavericks @ PHI 76ers",
                    "side": "PHI 76ers",
                    "line": -8.5,
                    "american": -110,
                },
                {
                    "market": "spread",
                    "event_name": "LA Lakers @ MIN Timberwolves",
                    "side": "LA Lakers",
                    "line": -2.5,
                    "american": -110,
                },
            ]
        },
    )
    by_home = {game.home_abbrev: game for game in games}
    assert by_home["PHI"].away_abbrev == "DAL"
    assert by_home["PHI"].spread_line == -8.5
    assert by_home["MIN"].away_abbrev == "LAL"


def test_nested_team_markets_skip_alternates_and_partial_periods():
    games = games_from_payload(
        "pinnacle",
        {
            "games": [
                {
                    "label": "Atlanta Hawks vs Denver Nuggets",
                    "start_time": "2026-12-18T02:10:00Z",
                    "team_markets": {
                        "moneyline": [
                            {
                                "period": 0,
                                "lines": [
                                    {
                                        "side": "home",
                                        "team": "Denver Nuggets",
                                        "american": -171,
                                    },
                                    {
                                        "side": "away",
                                        "team": "Atlanta Hawks",
                                        "american": 153,
                                    },
                                ],
                            }
                        ],
                        "spread": [
                            {
                                "period": 0,
                                "lines": [
                                    {
                                        "side": "home",
                                        "team": "Denver Nuggets",
                                        "points": -4.5,
                                        "american": -104,
                                    },
                                    {
                                        "side": "away",
                                        "team": "Atlanta Hawks",
                                        "points": 4.5,
                                        "american": -106,
                                    },
                                ],
                            },
                            {
                                "period": 0,
                                "is_alternate": True,
                                "lines": [
                                    {
                                        "side": "home",
                                        "team": "Denver Nuggets",
                                        "points": -2.0,
                                        "american": -153,
                                    }
                                ],
                            },
                            {
                                "period": 1,
                                "lines": [
                                    {
                                        "side": "home",
                                        "team": "Denver Nuggets",
                                        "points": -1.5,
                                        "american": -110,
                                    }
                                ],
                            },
                        ],
                        "total": [
                            {
                                "period": 0,
                                "lines": [
                                    {"side": "over", "points": 234.5, "american": -102},
                                    {"side": "under", "points": 234.5, "american": -110},
                                ],
                            }
                        ],
                    },
                }
            ]
        },
    )

    assert len(games) == 1
    game = games[0]
    assert game.away_abbrev == "ATL"
    assert game.home_abbrev == "DEN"
    assert game.spread_line == -4.5
    assert game.total == 234.5
    assert game.board is not None
    assert game.board.home.moneyline == -171


def test_load_uses_latest_snapshot_only(tmp_path: Path):
    folder = tmp_path / "fanduel" / "nba" / "team"
    _write(
        folder / "fanduel_nba_2026-12-16_team.parquet",
        {
            "game_lines": [
                {
                    "market": "spread",
                    "event_name": "Boston Celtics @ Miami Heat",
                    "side": "Miami Heat",
                    "line": -3.5,
                    "american": -110,
                }
            ]
        },
    )
    _write(
        folder / "fanduel_nba_2026-12-17_team.parquet",
        {
            "game_lines": [
                {
                    "market": "spread",
                    "event_name": "Dallas Mavericks @ Philadelphia 76ers",
                    "side": "Philadelphia 76ers",
                    "line": -7.5,
                    "american": -110,
                }
            ]
        },
    )

    games = load_scraper_team_odds("nba", root=tmp_path)
    assert [game.home_abbrev for game in games] == ["PHI"]
    assert games[0].sportsbook == "fanduel"


def test_nba_odds_route_reads_scraper_snapshots(monkeypatch, tmp_path: Path):
    _write(
        tmp_path / "novig" / "nba" / "team" / "novig_nba_team.parquet",
        {
            "games": [
                {
                    "name": "Dallas Mavericks @ Philadelphia 76ers",
                    "scheduled": "2026-12-18T00:05:00Z",
                    "competitors": [
                        {"name": "Philadelphia 76ers", "abbreviation": "PHI", "seq": 0},
                        {"name": "Dallas Mavericks", "abbreviation": "DAL", "seq": 1},
                    ],
                    "team_markets": {
                        "moneyline": [
                            {"name": "PHI", "american": -300, "line": None},
                            {"name": "DAL", "american": 292, "line": None},
                        ],
                        "spread": [
                            {"name": "PHI -8.5", "american": -108, "line": -8.5},
                            {"name": "DAL +8.5", "american": 106, "line": 8.5},
                        ],
                        "total": [
                            {"name": "Over 224.5", "american": -102, "line": 224.5},
                            {"name": "Under 224.5", "american": -104, "line": 224.5},
                        ],
                    },
                }
            ]
        },
    )
    monkeypatch.setattr(nba_odds, "SNAPSHOT_ROOT", tmp_path)
    nba_odds._cache.clear()

    import asyncio

    body = asyncio.run(nba_odds.get_today_odds())
    assert body.error is None
    assert len(body.book_boards) == 1
    board = body.book_boards[0]
    assert board.sportsbook == "novig"
    assert board.away_abbrev == "DAL"
    assert board.home_abbrev == "PHI"
    assert board.board is not None
    assert board.board.home.spread is not None
    assert board.board.home.spread.price == -108


def _vs_team_payload(away: str, home: str) -> dict:
    return {
        "games": [
            {
                "name": f"{away} vs {home}",
                "scheduled": "2026-12-22T00:00:00Z",
                "competitors": [
                    {"name": away, "seq": 0},
                    {"name": home, "seq": 1},
                ],
                "team_markets": {
                    "moneyline": [
                        {"name": away, "american": -117, "line": None},
                        {"name": home, "american": 113, "line": None},
                    ],
                    "spread": [
                        {"name": away, "american": -110, "line": -1.5},
                        {"name": home, "american": -110, "line": 1.5},
                    ],
                    "total": [
                        {"name": "Over", "american": -110, "line": 216.5},
                        {"name": "Under", "american": -110, "line": 216.5},
                    ],
                },
            }
        ]
    }


def test_kalshi_vs_title_keeps_away_then_home():
    games = games_from_payload("kalshi", _vs_team_payload("Philadelphia", "Charlotte"))
    assert len(games) == 1
    game = games[0]
    assert game.away_abbrev == "PHI"
    assert game.home_abbrev == "CHA"
    assert game.away_moneyline == -117
    assert game.home_moneyline == 113
    assert game.board is not None
    assert game.board.away.spread is not None
    assert game.board.away.spread.line == -1.5


def test_polymarket_vs_title_keeps_away_then_home():
    games = games_from_payload("polymarket", _vs_team_payload("76ers", "Hornets"))
    assert len(games) == 1
    game = games[0]
    assert game.sportsbook == "polymarket"
    assert game.away_abbrev == "PHI"
    assert game.home_abbrev == "CHA"
    assert game.away_moneyline == -117
    assert game.home_moneyline == 113


def test_preview_books_use_kalshi_and_polymarket_instead_of_underdog():
    books = [book for book, _folder in SCRAPER_BOOKS]
    assert "underdog" not in books
    assert "kalshi" in books
    assert "polymarket" in books


def test_load_reads_polymarket_and_skips_underdog(tmp_path: Path):
    _write(
        tmp_path / "polymarket" / "nba" / "team" / "polymarket_nba_team.parquet",
        _vs_team_payload("76ers", "Hornets"),
    )
    _write(
        tmp_path / "underdogs" / "nba" / "team" / "underdog_nba_team.parquet",
        {
            "game_lines": [
                {
                    "market": "moneyline",
                    "event_name": "Philadelphia 76ers @ Charlotte Hornets",
                    "side": "Philadelphia 76ers",
                    "american": -121,
                },
                {
                    "market": "moneyline",
                    "event_name": "Philadelphia 76ers @ Charlotte Hornets",
                    "side": "Charlotte Hornets",
                    "american": 105,
                },
            ]
        },
    )

    games = load_scraper_team_odds("nba", root=tmp_path)
    assert [game.sportsbook for game in games] == ["polymarket"]
    assert games[0].away_abbrev == "PHI"
    assert games[0].home_abbrev == "CHA"
