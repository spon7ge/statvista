"""Setup dates and market lookup use the Eastern slate date."""

from types import SimpleNamespace

from app.domains.nba.simulation.assemble import (
    _market_from_odds,
    _starter_keys,
    slate_et_date,
)


def test_utc_game_date_uses_the_eastern_tip_date() -> None:
    detail = SimpleNamespace(
        game_date="2026-12-26",
        kickoff="2026-12-26T01:00Z",
    )
    assert slate_et_date(detail) == "2026-12-25"


def test_afternoon_tip_keeps_the_same_eastern_date() -> None:
    detail = SimpleNamespace(
        game_date="2026-12-25",
        kickoff="2026-12-25T20:00Z",
    )
    assert slate_et_date(detail) == "2026-12-25"


def test_projected_starter_matches_a_generation_suffix() -> None:
    starters = [SimpleNamespace(name="Derrick Jones", gtd=False)]
    keys = _starter_keys(starters, {"derrick jones jr."})
    assert "derrick jones jr." in keys
    assert keys["derrick jones jr."].name == "Derrick Jones"


def test_market_prefers_a_book_that_has_both_spread_and_total() -> None:
    odds = {
        "by_book": {
            "draftkings": {"home_spread": -5.5, "total": None, "game_total": None},
            "fliff": {"home_spread": -5.5, "total": 228.5, "game_total": 228.5},
        }
    }
    market = _market_from_odds(odds, None)
    assert market == {"margin": 5.5, "total": 228.5}
