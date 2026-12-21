"""Normalized quote keys, book mappers, and board finalization."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from src.odds.normalize.finalize import finalize_board
from src.odds.normalize.keys import format_line, quote_key, slug
from src.odds.normalize.mappers import (
    bovada_props_to_quotes,
    bovada_team_to_quotes,
    exchange_prop_rows_to_quotes,
    exchange_team_rows_to_quotes,
    kalshi_props_to_quotes,
    kalshi_team_to_quotes,
    polymarket_props_to_quotes,
    polymarket_team_to_quotes,
    pinnacle_prop_rows_to_quotes,
    pinnacle_team_rows_to_quotes,
    prizepicks_rows_to_quotes,
    sportsbook_rows_to_quotes,
    team_line_rows_to_quotes,
    underdog_rows_to_quotes,
)
from src.odds.normalize.schema import NormalizedQuote

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "normalize"
_WHEN = datetime(2026, 12, 17, 16, 0, tzinfo=timezone.utc)


def _load(name: str) -> dict:
    return json.loads((_FIXTURES / name).read_text(encoding="utf-8"))


def _when(payload: dict) -> datetime:
    return datetime.fromisoformat(payload["scraped_at"])


def _quote(**overrides: object) -> NormalizedQuote:
    fields: dict[str, object] = {
        "league": "nba",
        "kind": "prop",
        "book": "draftkings",
        "market_raw": "player_points",
        "side": "over",
        "pricing": "american",
        "scraped_at": _WHEN,
        "subject_name": "Austin Reaves",
        "line": Decimal("24.5"),
        "price_american": -110,
    }
    fields.update(overrides)
    return NormalizedQuote(**fields)  # type: ignore[arg-type]


def test_format_line_plain_decimal() -> None:
    assert format_line("24.50") == "24.5"
    assert format_line(Decimal("24.50")) == "24.5"
    assert format_line(Decimal("-0")) == "0"
    assert format_line("-0.0") == "0"
    assert format_line("-1.50") == "-1.5"
    assert format_line(None) == "-"


def test_slug_strips_accents_and_collapses() -> None:
    assert slug("José Alvarado") == "jose_alvarado"
    assert slug("Points  --  Reb") == "points_reb"


def test_quote_key_distinguishes_alternates_and_variants() -> None:
    main = _quote(line=Decimal("24.50"))
    alt = _quote(line=Decimal("25.5"), price_american=-150)
    demon = _quote(
        book="prizepicks",
        pricing="pickem",
        side="pick",
        variant="demon",
        line=Decimal("26.5"),
        price_american=None,
        market_raw="Points",
    )
    goblin = _quote(
        book="prizepicks",
        pricing="pickem",
        side="pick",
        variant="goblin",
        line=Decimal("26.5"),
        price_american=None,
        market_raw="Points",
    )

    assert quote_key(main).split("|")[8] == "24.5"
    assert quote_key(main) != quote_key(alt)
    assert quote_key(demon) != quote_key(goblin)
    assert quote_key(main) == quote_key(_quote(line=Decimal("24.50")))


def test_quote_key_uses_team_for_spread_and_dash_for_total() -> None:
    spread = _quote(
        kind="game",
        book="pinnacle",
        market_raw="spread",
        side="home",
        subject_name="New York Liberty",
        team="New York Liberty",
        line=Decimal("-1.5"),
        book_event_id="1633005317",
        period="0",
    )
    total = _quote(
        kind="game",
        book="pinnacle",
        market_raw="total",
        side="over",
        subject_name=None,
        line=Decimal("164.5"),
        book_event_id="1633005317",
    )
    spread_key = quote_key(spread).split("|")
    total_key = quote_key(total).split("|")
    assert spread_key[6] == "new_york_liberty"
    assert spread_key[7] == "-"
    assert total_key[6] == "-"
    assert total_key[7] == "over"


def test_prizepicks_mapper_is_one_pickem_side() -> None:
    quotes = prizepicks_rows_to_quotes(_load("prizepicks_rows.json")["rows"])
    assert len(quotes) == 1
    quote = quotes[0]
    assert quote.book == "prizepicks"
    assert quote.kind == "prop"
    assert quote.side == "pick"
    assert quote.variant == "demon"
    assert quote.pricing == "pickem"
    assert quote.price_american is None
    assert quote.line == Decimal("24.50")
    assert quote.subject_name == "José Alvarado"


def test_underdog_mapper_normalizes_higher_and_keeps_multiplier() -> None:
    quotes = underdog_rows_to_quotes(_load("underdog_rows.json")["rows"])
    quote = quotes[0]
    assert quote.book == "underdog"
    assert quote.side == "over"
    assert quote.pricing == "dfs_multiplier"
    assert quote.price_american == -112
    assert quote.payout_multiplier == Decimal("1.06")


def test_draftkings_and_fanduel_mappers() -> None:
    draftkings = sportsbook_rows_to_quotes(
        _load("draftkings_rows.json")["rows"],
        book="draftkings",
    )[0]
    fanduel = sportsbook_rows_to_quotes(
        _load("fanduel_rows.json")["rows"],
        book="fanduel",
    )[0]
    assert draftkings.book == "draftkings"
    assert draftkings.side == "over"
    assert draftkings.pricing == "american"
    assert draftkings.price_american == -120
    assert fanduel.book == "fanduel"
    assert fanduel.side == "under"


def test_pinnacle_prop_and_team_mappers() -> None:
    prop = pinnacle_prop_rows_to_quotes(_load("pinnacle_prop_rows.json")["rows"])[0]
    team = pinnacle_team_rows_to_quotes(_load("pinnacle_team_rows.json")["rows"])[0]
    assert prop.book == "pinnacle"
    assert prop.kind == "prop"
    assert prop.pricing == "american"
    assert prop.subject_name == "A'ja Wilson"
    assert team.kind == "game"
    assert team.side == "home"
    assert team.period == "0"
    assert team.is_main is True
    assert team.price_decimal == Decimal("1.746")
    assert team.book_event_id == "1633005317"


def test_prophetx_and_novig_mappers() -> None:
    prophetx = _load("prophetx_rows.json")
    prop = exchange_prop_rows_to_quotes(prophetx["props"], book="prophetx")[0]
    total = exchange_team_rows_to_quotes(prophetx["team"], book="prophetx")[0]
    novig = exchange_prop_rows_to_quotes(_load("novig_rows.json")["props"], book="novig")[0]
    assert prop.book == "prophetx"
    assert prop.pricing == "exchange"
    assert prop.stake == Decimal("12.50")
    assert prop.is_main is True
    assert total.kind == "game"
    assert total.side == "over"
    assert total.subject_name is None
    assert novig.book == "novig"
    assert novig.is_main is False
    assert novig.book_event_id == "0f5c2c3a-1b2c-4d5e-8f90-aabbccddeeff"


def test_kalshi_mapper_stores_the_ask() -> None:
    payload = _load("kalshi_games.json")
    scraped_at = _when(payload)
    prop = kalshi_props_to_quotes(
        payload["props_games"],
        league=payload["league"],
        scraped_at=scraped_at,
    )[0]
    spread = kalshi_team_to_quotes(
        payload["team_games"],
        league=payload["league"],
        scraped_at=scraped_at,
    )[0]
    assert prop.book == "kalshi"
    assert prop.pricing == "probability"
    assert prop.price_prob == Decimal("0.40")
    assert prop.price_american == 150
    assert prop.stake == Decimal("13.86")
    assert prop.is_main is True
    assert spread.kind == "game"
    assert spread.side == "away"
    assert spread.subject_name == "Phoenix"
    assert spread.line == Decimal("-7.5")
    assert spread.price_prob == Decimal("0.48")


def _tennis_team_game(markets: dict) -> dict:
    return {
        "event_id": "swiatek-opponent",
        "name": "Iga Swiatek vs Opponent",
        "scheduled": "2099-01-01T18:00:00+00:00",
        "team_markets": markets,
    }


def test_kalshi_team_rewrites_set_unit_spread_and_keeps_games_spread() -> None:
    quotes = kalshi_team_to_quotes(
        [
            _tennis_team_game(
                {
                    "spread": [
                        {
                            "name": "Iga Swiatek",
                            "line": -1.5,
                            "american": -110,
                            "unit": "sets",
                        },
                        {
                            "name": "Iga Swiatek",
                            "line": -3.5,
                            "american": -105,
                            "unit": "games",
                        },
                    ]
                }
            )
        ],
        league="tennis",
        scraped_at=_WHEN,
    )
    by_line = {quote.line: quote.market_raw for quote in quotes}
    assert by_line[Decimal("-1.5")] == "set_spread"
    assert by_line[Decimal("-3.5")] == "spread"


def test_polymarket_team_rewrites_set_unit_total_and_keeps_games_total() -> None:
    quotes = polymarket_team_to_quotes(
        [
            _tennis_team_game(
                {
                    "total": [
                        {
                            "name": "Over",
                            "line": 2.5,
                            "american": -110,
                            "unit": "sets",
                        },
                        {
                            "name": "Over",
                            "line": 22.5,
                            "american": -105,
                            "unit": "games",
                        },
                    ]
                }
            )
        ],
        league="tennis",
        scraped_at=_WHEN,
    )
    by_line = {quote.line: quote.market_raw for quote in quotes}
    assert by_line[Decimal("2.5")] == "total_sets"
    assert by_line[Decimal("22.5")] == "total"


def test_polymarket_mapper_stores_the_ask() -> None:
    quotes = polymarket_props_to_quotes(
        [
            {
                "event_id": "suns-wolves",
                "name": "Suns vs Timberwolves",
                "scheduled": "2026-12-22T04:00:00+00:00",
                "competitors": [
                    {"name": "Suns", "seq": 0},
                    {"name": "Timberwolves", "seq": 1},
                ],
                "props": [
                    {
                        "player": "Devin Booker",
                        "stat": "points",
                        "line": 29.5,
                        "over": {"american": 150, "ask": "0.40"},
                        "under": {"american": -163, "ask": "0.62"},
                        "is_main": True,
                    }
                ],
            }
        ],
        league="nba",
        scraped_at=_WHEN,
    )
    assert quotes[0].book == "polymarket"
    assert quotes[0].pricing == "probability"
    assert quotes[0].price_prob == Decimal("0.40")
    assert quotes[0].price_american == 150
    assert quotes[0].is_main is True


def test_bovada_mapper_reads_snapshot_games() -> None:
    payload = _load("bovada_games.json")
    scraped_at = _when(payload)
    prop = bovada_props_to_quotes(
        payload["games"],
        league=payload["league"],
        scraped_at=scraped_at,
    )
    team = bovada_team_to_quotes(
        payload["games"],
        league=payload["league"],
        scraped_at=scraped_at,
    )[0]
    assert [quote.side for quote in prop] == ["over", "under"]
    assert prop[0].pricing == "american"
    assert prop[0].price_decimal == Decimal("1.833")
    assert prop[0].book_event_id == "34774816"
    assert team.side == "away"
    assert team.home_team == "Minnesota Timberwolves"
    assert team.away_team == "Los Angeles Lakers"
    assert team.period == "0"


def test_team_line_mappers() -> None:
    prize = _load("prizepicks_team_lines.json")
    dog = _load("underdog_team_lines.json")
    moneyline = team_line_rows_to_quotes(
        prize["game_lines"],
        book="prizepicks",
        league=prize["league"],
        scraped_at=_when(prize),
    )[0]
    total = team_line_rows_to_quotes(
        dog["game_lines"],
        book="underdog",
        league=dog["league"],
        scraped_at=_when(dog),
    )[0]
    assert moneyline.kind == "game"
    assert moneyline.side == "home"
    assert moneyline.subject_name == "Dallas Mavericks"
    assert moneyline.pricing == "american"
    assert moneyline.price_american == -239
    assert total.book == "underdog"
    assert total.side == "under"
    assert total.subject_name is None
    assert total.line == Decimal("6.5")


def test_finalize_board_marks_the_balanced_line_and_drops_dupes(caplog: pytest.LogCaptureFixture) -> None:
    balanced = [
        _quote(line=Decimal("24.5"), side="over", price_american=-110),
        _quote(line=Decimal("24.5"), side="under", price_american=-110),
    ]
    alt = [
        _quote(line=Decimal("25.5"), side="over", price_american=-150),
        _quote(line=Decimal("25.5"), side="under", price_american=130),
    ]
    duplicate = _quote(line=Decimal("24.5"), side="over", price_american=-105)
    with caplog.at_level(logging.INFO):
        board = finalize_board([*balanced, *alt, duplicate])

    by_key = {quote_key(quote): quote for quote in board}
    assert len(board) == 4
    assert "dropped 1" in caplog.text
    main_over = by_key[quote_key(balanced[0])]
    alt_over = by_key[quote_key(alt[0])]
    assert main_over.is_main is True
    assert main_over.price_american == -105
    assert alt_over.is_main is False


def test_pinnacle_spread_key_includes_period_zero() -> None:
    quote = _quote(
        kind="game",
        book="pinnacle",
        market_raw="spread",
        side="home",
        subject_name="New York Liberty",
        team="New York Liberty",
        line=Decimal("-1.50"),
        book_event_id="1633005317",
        period="0",
    )
    assert quote_key(quote) == (
        "nba|game|pinnacle|1633005317|spread|0|new_york_liberty|-|-1.5|-"
    )


def test_finalize_marks_the_balanced_spread_pair() -> None:
    def spread(team: str, side: str, line: str, price: int) -> NormalizedQuote:
        return _quote(
            kind="game",
            book="bovada",
            market_raw="spread",
            side=side,
            subject_name=team,
            team=team,
            line=Decimal(line),
            price_american=price,
            book_event_id="34774816",
        )

    board = finalize_board(
        [
            spread("Los Angeles Lakers", "away", "-3.5", -110),
            spread("Minnesota Timberwolves", "home", "3.5", -110),
            spread("Los Angeles Lakers", "away", "-7.5", -150),
            spread("Minnesota Timberwolves", "home", "7.5", 130),
        ]
    )
    mains = sorted(format_line(quote.line) for quote in board if quote.is_main)
    assert mains == ["-3.5", "3.5"]


def test_team_totals_keep_a_distinct_key_per_team() -> None:
    games = [
        {
            "event_id": "34774816",
            "participants": ["Los Angeles Lakers", "Minnesota Timberwolves"],
            "team_markets": {
                "total": [
                    {
                        "period": 0,
                        "lines": [
                            {"team": "Los Angeles Lakers", "side": "over", "points": 110.5, "american": -115},
                            {"team": "Minnesota Timberwolves", "side": "over", "points": 110.5, "american": -120},
                            {"side": "over", "points": 220.5, "american": -105},
                        ],
                    }
                ]
            },
        }
    ]
    quotes = bovada_team_to_quotes(games, league="nba", scraped_at=_WHEN)
    board = finalize_board(quotes)
    assert len(board) == 3
    by_subject = {quote.subject_name: quote for quote in board}
    assert set(by_subject) == {"Los Angeles Lakers", "Minnesota Timberwolves", None}
    assert by_subject["Los Angeles Lakers"].market_raw == "team_total"
    assert by_subject[None].market_raw == "total"
    assert len({quote_key(quote) for quote in board}) == 3


def test_whole_number_float_american_price_is_kept() -> None:
    row = _load("draftkings_rows.json")["rows"][0]
    row["american_price"] = 150.0
    quote = sportsbook_rows_to_quotes([row], book="draftkings")[0]
    assert quote.price_american == 150


def test_finalize_board_accepts_tennis() -> None:
    quote = _quote(league="tennis", market_raw="aces", side="over")
    partner = _quote(league="tennis", market_raw="aces", side="under")
    board = finalize_board([quote, partner])
    assert {row.league for row in board} == {"tennis"}


def test_finalize_board_keeps_an_explicit_main_flag() -> None:
    flagged = _quote(is_main=False, price_american=-110, side="over")
    partner = _quote(is_main=False, price_american=-110, side="under")
    board = finalize_board([flagged, partner])
    assert [quote.is_main for quote in board] == [False, False]


def test_tennis_vs_event_maps_moneyline_spread_and_total():
    when = datetime(2026, 12, 20, 22, 0, tzinfo=timezone.utc)
    quotes = team_line_rows_to_quotes(
        [
            {
                "market": "moneyline",
                "event_name": "Ichino Horikawa vs Ayana Yaguchi",
                "start_time": "2026-12-21T01:00:00Z",
                "side": "Ichino Horikawa",
                "line": None,
                "american": -120,
            },
            {
                "market": "spread",
                "event_name": "Ichino Horikawa vs Ayana Yaguchi",
                "start_time": "2026-12-21T01:00:00Z",
                "side": "Ayana Yaguchi",
                "line": 1.5,
                "american": -185,
            },
            {
                "market": "total",
                "event_name": "Ichino Horikawa vs Ayana Yaguchi",
                "start_time": "2026-12-21T01:00:00Z",
                "side": "over",
                "line": 21.5,
                "american": -110,
            },
        ],
        book="draftkings",
        league="tennis",
        scraped_at=when,
    )
    by_market = {(quote.market_raw, quote.side, quote.subject_name) for quote in quotes}
    assert ("moneyline", "away", "Ichino Horikawa") in by_market
    assert ("spread", "home", "Ayana Yaguchi") in by_market
    assert ("total", "over", None) in by_market
