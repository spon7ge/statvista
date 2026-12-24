"""Matchup odds come from scraper snapshots, not an external odds API."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pandas as pd
import pytest

from app.core.scraper_team_odds import (
    SCRAPER_BOOKS,
    games_from_payload,
    load_api_team_odds,
    load_scraper_team_odds,
)
from app.domains.mlb import odds as mlb_odds
from app.domains.nba import odds as nba_odds
from app.domains.nfl import odds as nfl_odds
from app.providers.pinnacle import team_odds as wnba_odds
from app.domains.mlb.prop_stat_keys import canonical_stat_key_from_sharp_mlb
from app.domains.nfl.prop_stat_keys import canonical_nfl_stat_key
from src.odds.propline import LEAGUES as PROPLINE_LEAGUES


@pytest.fixture(autouse=True)
def snapshot_files_for_every_league(monkeypatch):
    """A developer's .env can switch leagues to PropLine. Start with it off."""
    monkeypatch.setattr(nba_odds, "ODDS_PROPLINE_LEAGUES", frozenset())
    monkeypatch.setattr(nfl_odds, "ODDS_PROPLINE_LEAGUES", frozenset())
    monkeypatch.setattr(mlb_odds, "ODDS_PROPLINE_LEAGUES", frozenset())
    monkeypatch.setattr(wnba_odds, "ODDS_PROPLINE_LEAGUES", frozenset())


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


def _nfl_game_lines(event_name: str, away: str, home: str) -> dict:
    return {
        "game_lines": [
            {
                "market": "moneyline",
                "event_name": event_name,
                "start_time": "2026-12-25T01:15:00Z",
                "side": away,
                "american": -360,
            },
            {
                "market": "moneyline",
                "event_name": event_name,
                "start_time": "2026-12-25T01:15:00Z",
                "side": home,
                "american": 290,
            },
            {
                "market": "spread",
                "event_name": event_name,
                "start_time": "2026-12-25T01:15:00Z",
                "side": away,
                "line": -7.0,
                "american": -108,
            },
            {
                "market": "spread",
                "event_name": event_name,
                "start_time": "2026-12-25T01:15:00Z",
                "side": home,
                "line": 7.0,
                "american": -112,
            },
            {
                "market": "total",
                "event_name": event_name,
                "start_time": "2026-12-25T01:15:00Z",
                "side": "over",
                "line": 36.5,
                "american": -109,
            },
            {
                "market": "total",
                "event_name": event_name,
                "start_time": "2026-12-25T01:15:00Z",
                "side": "under",
                "line": 36.5,
                "american": -110,
            },
        ]
    }


def test_nfl_load_maps_fanduel_full_team_names(tmp_path: Path):
    _write(
        tmp_path / "fanduel" / "nfl" / "team" / "fanduel_nfl_team.parquet",
        _nfl_game_lines(
            "Houston Texans @ Philadelphia Eagles",
            "Houston Texans",
            "Philadelphia Eagles",
        ),
    )

    games = load_scraper_team_odds("nfl", root=tmp_path)

    assert len(games) == 1
    game = games[0]
    assert game.sportsbook == "fanduel"
    assert game.away_abbrev == "HOU"
    assert game.home_abbrev == "PHI"
    assert game.away_moneyline == -360
    assert game.home_moneyline == 290
    assert game.spread_team_abbrev == "HOU"
    assert game.spread_line == -7.0
    assert game.total == 36.5


def test_nfl_prophetx_full_name_quotes_fill_moneyline_and_spread(tmp_path: Path):
    _write(
        tmp_path / "prophetx" / "nfl" / "team" / "prophetx_nfl_team.parquet",
        {
            "games": [
                {
                    "name": "Houston Texans at Philadelphia Eagles",
                    "scheduled": "2026-12-25T01:15:00Z",
                    "competitors": [
                        {
                            "name": "Philadelphia Eagles",
                            "abbreviation": "PHI",
                            "seq": 0,
                        },
                        {
                            "name": "Houston Texans",
                            "abbreviation": "HOU",
                            "seq": 1,
                        },
                    ],
                    "team_markets": {
                        "moneyline": [
                            {"name": "Philadelphia Eagles", "american": 300},
                            {"name": "Houston Texans", "american": -315},
                        ],
                        "spread": [
                            {
                                "name": "Philadelphia Eagles +7",
                                "american": -104,
                                "line": 7,
                            },
                            {
                                "name": "Houston Texans -7",
                                "american": -101,
                                "line": -7,
                            },
                        ],
                        "total": [
                            {"name": "over 36.5", "american": -109, "line": 36.5},
                            {"name": "under 36.5", "american": 103, "line": 36.5},
                        ],
                    },
                }
            ]
        },
    )

    games = load_scraper_team_odds("nfl", root=tmp_path)

    assert len(games) == 1
    game = games[0]
    assert game.away_abbrev == "HOU"
    assert game.home_abbrev == "PHI"
    assert game.away_moneyline == -315
    assert game.home_moneyline == 300
    assert game.board is not None
    assert game.board.away.spread is not None
    assert game.board.away.spread.line == -7
    assert game.board.home.spread is not None
    assert game.board.home.spread.line == 7
    assert game.total == 36.5


def test_nfl_kalshi_event_id_keeps_away_then_home(tmp_path: Path):
    _write(
        tmp_path / "kalshi" / "nfl" / "team" / "kalshi_nfl_team.parquet",
        {
            "games": [
                {
                    "event_id": "26DEC24HOUPHI",
                    "name": "Philadelphia vs Houston",
                    "scheduled": "2026-12-25T04:15:00Z",
                    "competitors": [
                        {"name": "Philadelphia", "seq": 0},
                        {"name": "Houston", "seq": 1},
                    ],
                    "team_markets": {
                        "moneyline": [
                            {"name": "Philadelphia", "american": 300},
                            {"name": "Houston", "american": -317},
                        ],
                        "spread": [
                            {"name": "Houston", "american": 113, "line": -7.5},
                            {"name": "Philadelphia", "american": -117, "line": 7.5},
                        ],
                        "total": [
                            {"name": "Over 35.5", "american": -122, "line": 35.5},
                            {"name": "Under 35.5", "american": 117, "line": 35.5},
                        ],
                    },
                }
            ]
        },
    )

    games = load_scraper_team_odds("nfl", root=tmp_path)

    assert len(games) == 1
    game = games[0]
    assert game.sportsbook == "kalshi"
    assert game.away_abbrev == "HOU"
    assert game.home_abbrev == "PHI"
    assert game.away_moneyline == -317
    assert game.home_moneyline == 300
    assert game.spread_team_abbrev == "HOU"
    assert game.spread_line == -7.5


def test_nfl_polymarket_nicknames_map_to_espn_abbrevs(tmp_path: Path):
    _write(
        tmp_path / "polymarket" / "nfl" / "team" / "polymarket_nfl_team.parquet",
        {
            "games": [
                {
                    "name": "Texans vs. Eagles",
                    "scheduled": "2026-12-25T01:15:00Z",
                    "competitors": [
                        {"name": "Texans", "seq": 0},
                        {"name": "Eagles", "seq": 1},
                    ],
                    "team_markets": {
                        "moneyline": [
                            {"name": "Texans", "american": -317},
                            {"name": "Eagles", "american": 300},
                        ],
                        "spread": [
                            {"name": "Texans", "american": -110, "line": -7.5},
                            {"name": "Eagles", "american": -110, "line": 7.5},
                        ],
                        "total": [
                            {"name": "Over", "american": -110, "line": 36.5},
                            {"name": "Under", "american": -110, "line": 36.5},
                        ],
                    },
                }
            ]
        },
    )

    games = load_scraper_team_odds("nfl", root=tmp_path)

    assert len(games) == 1
    game = games[0]
    assert game.away_abbrev == "HOU"
    assert game.home_abbrev == "PHI"
    assert game.away_moneyline == -317
    assert game.home_moneyline == 300


def test_nfl_maps_washington_and_jacksonville_to_espn_abbrevs(tmp_path: Path):
    _write(
        tmp_path / "fanduel" / "nfl" / "team" / "fanduel_nfl_team.parquet",
        _nfl_game_lines(
            "Washington Commanders @ Jacksonville Jaguars",
            "Washington Commanders",
            "Jacksonville Jaguars",
        ),
    )
    _write(
        tmp_path / "kalshi" / "nfl" / "team" / "kalshi_nfl_team.parquet",
        {
            "games": [
                {
                    "event_id": "26DEC26WASMIN",
                    "name": "Washington vs Minnesota",
                    "scheduled": "2026-12-26T18:00:00Z",
                    "competitors": [
                        {"name": "Washington", "seq": 0},
                        {"name": "Minnesota", "seq": 1},
                    ],
                    "team_markets": {
                        "moneyline": [
                            {"name": "Washington", "american": 120},
                            {"name": "Minnesota", "american": -140},
                        ]
                    },
                },
                {
                    "event_id": "26DEC27JACDAL",
                    "name": "Jacksonville vs Dallas",
                    "scheduled": "2026-12-27T18:00:00Z",
                    "competitors": [
                        {"name": "Jacksonville", "seq": 0},
                        {"name": "Dallas", "seq": 1},
                    ],
                    "team_markets": {
                        "moneyline": [
                            {"name": "Jacksonville", "american": 150},
                            {"name": "Dallas", "american": -170},
                        ]
                    },
                },
            ]
        },
    )

    games = load_scraper_team_odds("nfl", root=tmp_path)
    by_book_home = {(game.sportsbook, game.home_abbrev): game for game in games}

    fanduel = by_book_home[("fanduel", "JAX")]
    assert fanduel.away_abbrev == "WSH"
    kalshi_was = by_book_home[("kalshi", "MIN")]
    assert kalshi_was.away_abbrev == "WSH"
    kalshi_jac = by_book_home[("kalshi", "DAL")]
    assert kalshi_jac.away_abbrev == "JAX"


def test_polymarket_picks_balanced_main_spread_and_total(tmp_path: Path):
    _write(
        tmp_path / "polymarket" / "nfl" / "team" / "polymarket_nfl_team.parquet",
        {
            "games": [
                {
                    "name": "Texans vs. Eagles",
                    "scheduled": "2026-12-25T01:15:00Z",
                    "competitors": [
                        {"name": "Texans", "seq": 0},
                        {"name": "Eagles", "seq": 1},
                    ],
                    "team_markets": {
                        "moneyline": [
                            {"name": "Texans", "american": -317},
                            {"name": "Eagles", "american": 300},
                        ],
                        "spread": [
                            {"name": "Texans", "american": -285, "line": -1.5},
                            {"name": "Eagles", "american": 257, "line": 1.5},
                            {"name": "Texans", "american": 113, "line": -7.5},
                            {"name": "Eagles", "american": -117, "line": 7.5},
                        ],
                        "total": [
                            {"name": "Over", "american": -669, "line": 24.5},
                            {"name": "Under", "american": 400, "line": 24.5},
                            {"name": "Over", "american": -108, "line": 36.5},
                            {"name": "Under", "american": -110, "line": 36.5},
                        ],
                    },
                }
            ]
        },
    )

    games = load_scraper_team_odds("nfl", root=tmp_path)

    assert len(games) == 1
    game = games[0]
    assert game.spread_team_abbrev == "HOU"
    assert game.spread_line == -7.5
    assert game.total == 36.5
    assert game.board is not None
    assert game.board.away.spread is not None
    assert game.board.away.spread.line == -7.5
    assert game.board.away.spread.price == 113
    assert game.board.home.spread is not None
    assert game.board.home.spread.line == 7.5
    assert game.board.away.total is not None
    assert game.board.away.total.line == 36.5
    assert game.board.away.total.price == -108


def _api_quote(book: str, market: str, side: str, line, price: int, **extra) -> dict:
    away, home = "San Antonio Spurs", "New York Knicks"
    return {
        "book": book,
        "market_raw": market,
        "side": side,
        "line": line,
        "price_american": price,
        "is_main": True,
        "team": {"away": away, "home": home}.get(side),
        "away_team": away,
        "home_team": home,
        "start_time": "2026-12-25T17:00:00+00:00",
        **extra,
    }


def test_api_quotes_become_book_boards(monkeypatch):
    quotes = [
        _api_quote("fanduel", "moneyline", "away", None, -156),
        _api_quote("pinnacle", "moneyline", "away", None, -156),
        _api_quote("pinnacle", "moneyline", "home", None, 138),
        _api_quote("pinnacle", "spread", "away", -3.5, -108),
        _api_quote("pinnacle", "spread", "home", 3.5, -112),
        _api_quote("pinnacle", "total", "over", 214.5, -110),
        _api_quote("pinnacle", "total", "under", 214.5, -110),
        # None of these belong on the board.
        _api_quote("prizepicks", "spread", "away", -4.5, -110),
        _api_quote("pinnacle", "team_total", "over", 110.5, -110),
        _api_quote("pinnacle", "spread", "away", -9.5, 300, is_main=False),
        _api_quote(
            "pinnacle", "moneyline", "away", None, 500, start_time="2026-12-29T17:00:00+00:00"
        ),
    ]
    monkeypatch.setattr("app.core.scraper_team_odds.get_quotes", lambda *_: quotes)

    games = load_api_team_odds("nba")

    assert [game.sportsbook for game in games] == ["pinnacle", "fanduel"]
    game = games[0]
    assert (game.away_abbrev, game.home_abbrev, game.game_date) == ("SAS", "NYK", "2026-12-25")
    assert (game.away_moneyline, game.home_moneyline) == (-156, 138)
    assert (game.spread_team_abbrev, game.spread_line, game.total) == ("SAS", -3.5, 214.5)


def test_api_quotes_keep_extra_propline_books(monkeypatch):
    quotes = [
        _api_quote("hardrock", "moneyline", "away", None, -120),
        _api_quote("hardrock", "moneyline", "home", None, 100),
        _api_quote("thescore", "moneyline", "away", None, -118),
        _api_quote("thescore", "moneyline", "home", None, -102),
        _api_quote("caesars", "moneyline", "away", None, -115),
        _api_quote("caesars", "moneyline", "home", None, -105),
    ]
    monkeypatch.setattr("app.core.scraper_team_odds.get_quotes", lambda *_: quotes)

    games = load_api_team_odds("nba")

    assert [game.sportsbook for game in games] == ["hardrock", "thescore", "caesars"]


def test_api_quotes_map_mlb_and_wnba_team_names(monkeypatch):
    mlb = [
        {
            **_api_quote("fanduel", "moneyline", "away", None, -130),
            "away_team": "Boston Red Sox",
            "home_team": "New York Yankees",
            "team": "Boston Red Sox",
        },
        {
            **_api_quote("fanduel", "moneyline", "home", None, 110),
            "away_team": "Boston Red Sox",
            "home_team": "New York Yankees",
            "team": "New York Yankees",
        },
    ]
    wnba = [
        {
            **_api_quote("fanduel", "moneyline", "away", None, -140),
            "away_team": "Las Vegas Aces",
            "home_team": "Atlanta Dream",
            "team": "Las Vegas Aces",
        },
        {
            **_api_quote("fanduel", "moneyline", "home", None, 120),
            "away_team": "Las Vegas Aces",
            "home_team": "Atlanta Dream",
            "team": "Atlanta Dream",
        },
    ]
    monkeypatch.setattr("app.core.scraper_team_odds.get_quotes", lambda league, *_: mlb if league == "mlb" else wnba)

    mlb_games = load_api_team_odds("mlb")
    wnba_games = load_api_team_odds("wnba")

    assert (mlb_games[0].away_abbrev, mlb_games[0].home_abbrev) == ("BOS", "NYY")
    assert (wnba_games[0].away_abbrev, wnba_games[0].home_abbrev) == ("LVA", "ATL")


@pytest.mark.parametrize(
    ("league", "module"),
    [("nba", nba_odds), ("nfl", nfl_odds), ("mlb", mlb_odds), ("wnba", wnba_odds)],
)
def test_league_reads_the_api_only_when_switched_on(monkeypatch, league, module):
    monkeypatch.setattr(module, "load_scraper_team_odds", lambda *_, **__: [])
    monkeypatch.setattr(
        module, "load_api_team_odds", lambda _: (_ for _ in ()).throw(RuntimeError("api"))
    )
    for leagues, error in ((frozenset(), None), (frozenset({league}), "api")):
        module._cache.clear()
        monkeypatch.setattr(module, "ODDS_PROPLINE_LEAGUES", leagues)
        assert asyncio.run(module.get_today_odds()).error == error
    module._cache.clear()


def test_every_propline_nfl_stat_name_reaches_the_prop_board():
    for names in PROPLINE_LEAGUES["nfl"].props.values():
        assert len({canonical_nfl_stat_key(name) for name in names} - {None}) == 1, names
        assert None not in {canonical_nfl_stat_key(name) for name in names}, names


def test_every_propline_mlb_stat_name_reaches_the_prop_board():
    from app.domains.mlb.prop_stat_keys import (
        canonical_stat_key_from_pp_mlb,
        canonical_stat_key_from_ud_mlb,
    )

    for prizepicks_name, underdog_name, book_name in PROPLINE_LEAGUES["mlb"].props.values():
        keys = {
            canonical_stat_key_from_pp_mlb(prizepicks_name),
            canonical_stat_key_from_ud_mlb(underdog_name),
            canonical_stat_key_from_sharp_mlb(book_name),
        }
        assert None not in keys, (prizepicks_name, underdog_name, book_name)
        assert len(keys) == 1, (prizepicks_name, underdog_name, book_name, keys)
