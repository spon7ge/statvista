from __future__ import annotations

from unittest.mock import patch

import pytest

from app.providers.pinnacle import team_odds as svc
from app.schemas.odds import WnbaOddsGame


def test_normalize_spread_and_total():
    rows = [
        {
            "away_team": "Las Vegas Aces",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-03T23:00:00Z",
            "market_type": "spread",
            "side": "home",
            "team": "Atlanta Dream",
            "points": -1.5,
            "american_price": -117,
        },
        {
            "away_team": "Las Vegas Aces",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-03T23:00:00Z",
            "market_type": "spread",
            "side": "away",
            "team": "Las Vegas Aces",
            "points": 1.5,
            "american_price": -103,
        },
        {
            "away_team": "Las Vegas Aces",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-03T23:00:00Z",
            "market_type": "total",
            "side": "over",
            "team": None,
            "points": 186.0,
            "american_price": -104,
        },
        {
            "away_team": "Las Vegas Aces",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-03T23:00:00Z",
            "market_type": "total",
            "side": "under",
            "team": None,
            "points": 186.0,
            "american_price": -120,
        },
    ]
    games = svc.normalize_pinnacle_team_rows(rows)
    assert len(games) == 1
    g = games[0]
    assert g.home_abbrev == "ATL" and g.away_abbrev == "LVA"
    assert g.spread_team_abbrev == "ATL" and g.spread_line == -1.5
    assert g.total == 186.0
    assert g.sportsbook == "pinnacle"
    assert g.game_date == "2026-08-03"
    assert g.board is not None
    assert g.board.away.spread is not None
    assert g.board.away.spread.line == 1.5
    assert g.board.away.spread.price == -103
    assert g.board.home.spread is not None
    assert g.board.home.spread.line == -1.5
    assert g.board.home.spread.price == -117
    assert g.board.away.total is not None
    assert g.board.away.total.side == "over"
    assert g.board.away.total.line == 186.0
    assert g.board.away.total.price == -104
    assert g.board.home.total is not None
    assert g.board.home.total.side == "under"
    assert g.board.home.total.price == -120


def test_normalize_includes_moneylines():
    rows = [
        {
            "away_team": "Las Vegas Aces",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-03T23:00:00Z",
            "market_type": "moneyline",
            "side": "home",
            "team": "Atlanta Dream",
            "points": None,
            "american_price": -145,
        },
        {
            "away_team": "Las Vegas Aces",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-03T23:00:00Z",
            "market_type": "moneyline",
            "side": "away",
            "team": "Las Vegas Aces",
            "points": None,
            "american_price": 125,
        },
        {
            "away_team": "Las Vegas Aces",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-03T23:00:00Z",
            "market_type": "spread",
            "side": "home",
            "team": "Atlanta Dream",
            "points": -1.5,
            "american_price": -117,
        },
        {
            "away_team": "Las Vegas Aces",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-03T23:00:00Z",
            "market_type": "total",
            "side": "over",
            "team": None,
            "points": 186.0,
            "american_price": -104,
        },
    ]
    games = svc.normalize_pinnacle_team_rows(rows)
    assert len(games) == 1
    g = games[0]
    assert g.away_moneyline == 125
    assert g.home_moneyline == -145
    assert g.board is not None
    assert g.board.away.moneyline == 125
    assert g.board.home.moneyline == -145


@pytest.fixture(autouse=True)
def clear_cache(monkeypatch):
    monkeypatch.setattr(svc, "ODDS_PROPLINE_LEAGUES", frozenset())
    svc._cache.clear()
    yield
    svc._cache.clear()


def test_get_today_odds_book_boards_order_px_novig_pin():
    pin_rows = [
        {
            "away_team": "Seattle Storm",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-10T23:00:00Z",
            "market_type": "spread",
            "side": "home",
            "team": "Atlanta Dream",
            "points": -2.5,
            "american_price": -110,
        },
    ]
    px_rows = [
        {
            "away_team": "Seattle Storm",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-10T23:00:00Z",
            "market_type": "total",
            "side": "over",
            "team": None,
            "points": 160.5,
            "american_price": -105,
        },
    ]
    novig_rows = [
        {
            "away_team": "Seattle Storm",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-10T23:00:00Z",
            "market_type": "spread",
            "side": "away",
            "team": "Seattle Storm",
            "points": 3.0,
            "american_price": -108,
        },
    ]

    with (
        patch(
            "app.providers.pinnacle.team_odds.fetch_latest_pinnacle_team",
            return_value=pin_rows,
        ),
        patch(
            "app.providers.pinnacle.team_odds.fetch_latest_prophetx_team",
            return_value=px_rows,
        ),
        patch(
            "app.providers.pinnacle.team_odds.fetch_latest_novig_team",
            return_value=novig_rows,
        ),
    ):
        body = __import__("asyncio").run(svc.get_today_odds())

    assert [g.sportsbook for g in body.book_boards] == [
        "prophetx",
        "novig",
        "pinnacle",
    ]
    assert all(
        g.sportsbook not in {"draftkings", "fanduel"} for g in body.book_boards
    )


def test_get_today_odds_book_boards_omits_failed_source():
    pin_rows = [
        {
            "away_team": "Seattle Storm",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-10T23:00:00Z",
            "market_type": "total",
            "side": "over",
            "team": None,
            "points": 161.0,
            "american_price": -110,
        },
    ]
    novig_rows = [
        {
            "away_team": "Seattle Storm",
            "home_team": "Atlanta Dream",
            "start_time": "2026-08-10T23:00:00Z",
            "market_type": "total",
            "side": "over",
            "team": None,
            "points": 160.5,
            "american_price": -105,
        },
    ]

    with (
        patch(
            "app.providers.pinnacle.team_odds.fetch_latest_pinnacle_team",
            return_value=pin_rows,
        ),
        patch(
            "app.providers.pinnacle.team_odds.fetch_latest_prophetx_team",
            side_effect=RuntimeError("px down"),
        ),
        patch(
            "app.providers.pinnacle.team_odds.fetch_latest_novig_team",
            return_value=novig_rows,
        ),
    ):
        body = __import__("asyncio").run(svc.get_today_odds())

    assert [g.sportsbook for g in body.book_boards] == ["novig", "pinnacle"]

