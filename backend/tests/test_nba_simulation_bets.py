"""EV is settled from SimulationRuns and real prices."""

from __future__ import annotations

import numpy as np
import pytest

from app.domains.nba.simulation.bets import (
    american_to_decimal,
    expected_value,
    price_bets,
    settle_line,
)
from app.domains.nba.simulation.engine import SimulationRuns


@pytest.fixture(autouse=True)
def _raw_prop_chances(monkeypatch):
    from app.domains.nba.simulation import bets

    monkeypatch.setattr(bets, "_PROP_CALIBRATION", {})


def test_ev_plus_120() -> None:
    decimal = american_to_decimal(120)
    assert decimal == 2.2
    # 6 wins, 4 losses, no push: win=0.6, loss=0.4
    ev = expected_value(win=0.6, loss=0.4, decimal_odds=decimal)
    assert abs(ev - (0.6 * 1.2 - 0.4)) < 1e-12


def test_ev_minus_137() -> None:
    decimal = american_to_decimal(-137)
    assert abs(decimal - (1 + 100 / 137)) < 1e-12
    ev = expected_value(win=0.55, loss=0.45, decimal_odds=decimal)
    assert abs(ev - (0.55 * (decimal - 1) - 0.45)) < 1e-12


def test_whole_number_line_can_push() -> None:
    values = np.array([20, 21, 22, 21, 20], dtype=np.int16)
    win, push, loss = settle_line(values, line=21, side="over")
    assert (win, push, loss) == (0.2, 0.4, 0.4)
    win, push, loss = settle_line(values, line=21, side="under")
    assert win == 0.4
    assert push == 0.4
    assert abs(loss - 0.2) < 1e-12


def _runs() -> SimulationRuns:
    # 4 runs, 2 players: A then B. Stats: points, rebounds, assists, threes.
    stats = np.array(
        [
            [[20, 5, 4, 2], [10, 8, 3, 1]],
            [[22, 6, 5, 3], [12, 7, 2, 0]],
            [[18, 4, 6, 1], [11, 9, 4, 2]],
            [[21, 5, 3, 2], [9, 6, 1, 1]],
        ],
        dtype=np.int16,
    )
    scores = np.array([[30, 28], [34, 31], [29, 33], [30, 27]], dtype=np.int16)
    return SimulationRuns(
        team_score=scores,
        player_stats=stats,
        player_keys=("player-a", "player-b"),
        stats=("points", "rebounds", "assists", "threes"),
    )


def test_pra_is_summed_per_run() -> None:
    runs = _runs()
    quotes = [
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "pts_rebs_asts",
            "side": "over",
            "line": 28.5,
            "american": -110,
            "book": "draftkings",
        }
    ]
    rows = price_bets(
        runs,
        quotes,
        books_same_line={},
        out_keys=set(),
        engine_stats=runs.stats,
        score_targeted=False,
        stale_books=set(),
        home_abbrev="BOS",
        away_abbrev="NYK",
    )
    # PRA per run: 29, 33, 28, 29. Over 28.5 hits 3/4.
    assert len(rows) == 1
    assert abs(rows[0]["simulated"] - 0.75) < 1e-9


def test_best_price_ignores_other_lines() -> None:
    runs = _runs()
    quotes = [
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "points",
            "side": "over",
            "line": 10.5,
            "american": -110,
            "book": "draftkings",
        }
    ]
    books_same_line = {
        ("player-a", "points", "over", 10.5): [
            {"book": "draftkings", "american": -110, "line": 10.5},
            {"book": "fanduel", "american": -105, "line": 10.5},
            {"book": "novig", "american": 120, "line": 21.5},
        ]
    }
    rows = price_bets(
        runs,
        quotes,
        books_same_line=books_same_line,
        out_keys=set(),
        engine_stats=runs.stats,
        score_targeted=False,
        stale_books=set(),
        home_abbrev="BOS",
        away_abbrev="NYK",
    )
    assert rows[0]["best_price"]["book"] == "fanduel"
    assert rows[0]["best_price"]["american"] == -105


def test_score_target_omits_game_lines() -> None:
    runs = _runs()
    quotes = [
        {
            "kind": "spread",
            "side": "home",
            "line": -4.5,
            "american": -110,
            "book": "draftkings",
            "label": "BOS -4.5",
        },
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "points",
            "side": "over",
            "line": 10.5,
            "american": -110,
            "book": "draftkings",
        },
    ]
    rows = price_bets(
        runs,
        quotes,
        books_same_line={},
        out_keys=set(),
        engine_stats=runs.stats,
        score_targeted=True,
        stale_books=set(),
        home_abbrev="BOS",
        away_abbrev="NYK",
    )
    assert all(row["kind"] != "spread" for row in rows)
    assert any(row["kind"] == "prop" for row in rows)


def test_spread_label_shows_the_book_line_for_a_favorite_and_underdog() -> None:
    from app.domains.nba.simulation.bets import _bet_label

    # Settlement stores home margin: BOS -4.5 is home_spread -4.5, stored as +4.5.
    assert (
        _bet_label(
            {"kind": "spread", "side": "home", "line": 4.5, "book_line": -4.5},
            "BOS",
            "NYK",
        )
        == "BOS -4.5"
    )
    assert (
        _bet_label(
            {"kind": "spread", "side": "away", "line": -4.5, "book_line": 4.5},
            "BOS",
            "NYK",
        )
        == "NYK +4.5"
    )
    # Home underdog: BOS +3.5, stored settlement line -3.5.
    assert (
        _bet_label(
            {"kind": "spread", "side": "home", "line": -3.5, "book_line": 3.5},
            "BOS",
            "NYK",
        )
        == "BOS +3.5"
    )
    assert (
        _bet_label(
            {"kind": "spread", "side": "away", "line": 3.5, "book_line": -3.5},
            "BOS",
            "NYK",
        )
        == "NYK -3.5"
    )


def test_props_settle_only_when_the_player_had_minutes() -> None:
    stats = np.array(
        [
            [[20, 5, 4, 2], [10, 8, 3, 1]],
            [[0, 0, 0, 0], [12, 7, 2, 0]],
            [[22, 4, 6, 1], [11, 9, 4, 2]],
            [[0, 0, 0, 0], [9, 6, 1, 1]],
        ],
        dtype=np.int16,
    )
    minutes = np.array(
        [[32.0, 28.0], [0.0, 30.0], [34.0, 27.0], [0.0, 29.0]],
        dtype=np.float32,
    )
    runs = SimulationRuns(
        team_score=np.array([[30, 28], [12, 31], [33, 29], [9, 27]], dtype=np.int16),
        player_stats=stats,
        player_keys=("player-a", "player-b"),
        stats=("points", "rebounds", "assists", "threes"),
        player_minutes=minutes,
    )
    quotes = [
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "points",
            "side": "over",
            "line": 10.5,
            "american": -110,
            "book": "draftkings",
        }
    ]
    rows = price_bets(
        runs,
        quotes,
        books_same_line={},
        out_keys=set(),
        engine_stats=runs.stats,
        score_targeted=False,
        stale_books=set(),
        home_abbrev="BOS",
        away_abbrev="NYK",
    )
    # Played 2 of 4 runs, both overs: still priced. DNP runs are voids, not unders.
    assert rows
    assert rows[0]["simulated"] == 1.0


def test_props_skip_when_the_player_sits_more_than_half_the_runs() -> None:
    stats = np.zeros((4, 2, 4), dtype=np.int16)
    stats[:, 1, 0] = 10
    stats[0, 0, 0] = 20
    minutes = np.array(
        [[32.0, 28.0], [0.0, 30.0], [0.0, 27.0], [0.0, 29.0]],
        dtype=np.float32,
    )
    runs = SimulationRuns(
        team_score=np.array([[30, 28], [12, 31], [11, 29], [9, 27]], dtype=np.int16),
        player_stats=stats,
        player_keys=("player-a", "player-b"),
        stats=("points", "rebounds", "assists", "threes"),
        player_minutes=minutes,
    )
    quotes = [
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "points",
            "side": "over",
            "line": 10.5,
            "american": -110,
            "book": "draftkings",
        }
    ]
    rows = price_bets(
        runs,
        quotes,
        books_same_line={},
        out_keys=set(),
        engine_stats=runs.stats,
        score_targeted=False,
        stale_books=set(),
        home_abbrev="BOS",
        away_abbrev="NYK",
    )
    assert rows == []


def test_market_line_engine_omits_game_bets() -> None:
    runs = _runs()
    quotes = [
        {
            "kind": "spread",
            "side": "home",
            "line": 4.5,
            "american": -110,
            "book": "draftkings",
        },
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "points",
            "side": "over",
            "line": 10.5,
            "american": -110,
            "book": "draftkings",
        },
    ]
    rows = price_bets(
        runs,
        quotes,
        books_same_line={},
        out_keys=set(),
        engine_stats=runs.stats,
        score_targeted=False,
        stale_books=set(),
        home_abbrev="BOS",
        away_abbrev="NYK",
        uses_market_lines=True,
    )
    assert all(row["kind"] != "spread" for row in rows)
    assert any(row["kind"] == "prop" for row in rows)


def test_out_player_props_are_skipped() -> None:
    runs = _runs()
    quotes = [
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "points",
            "side": "over",
            "line": 10.5,
            "american": -110,
            "book": "draftkings",
        }
    ]
    rows = price_bets(
        runs,
        quotes,
        books_same_line={},
        out_keys={"player-a"},
        engine_stats=runs.stats,
        score_targeted=False,
        stale_books=set(),
        home_abbrev="BOS",
        away_abbrev="NYK",
    )
    assert rows == []


def test_fake_engine_runs_pass_through_bets() -> None:
    runs = _runs()
    quotes = [
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "points",
            "side": "over",
            "line": 10.5,
            "american": 120,
            "book": "draftkings",
        }
    ]
    rows = price_bets(
        runs,
        quotes,
        books_same_line={},
        out_keys=set(),
        engine_stats=runs.stats,
        score_targeted=False,
        stale_books=set(),
        home_abbrev="BOS",
        away_abbrev="NYK",
    )
    assert rows
    assert rows[0]["kind"] == "prop"


def test_underdog_prop_is_priced_from_the_stored_american() -> None:
    runs = _runs()
    quotes = [
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "points",
            "side": "over",
            "line": 10.5,
            "american": -127,
            "book": "underdog",
        }
    ]
    rows = price_bets(
        runs,
        quotes,
        books_same_line={},
        out_keys=set(),
        engine_stats=runs.stats,
        score_targeted=False,
        stale_books=set(),
        home_abbrev="BOS",
        away_abbrev="NYK",
    )
    assert len(rows) == 1
    assert rows[0]["book"] == "underdog"
    assert rows[0]["american"] == -127
    decimal = american_to_decimal(-127)
    assert rows[0]["ev"] == pytest.approx(
        expected_value(win=rows[0]["win"], loss=rows[0]["loss"], decimal_odds=decimal)
    )


def test_underdog_can_be_the_best_price_on_the_same_line() -> None:
    runs = _runs()
    quotes = [
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "points",
            "side": "over",
            "line": 10.5,
            "american": -110,
            "book": "draftkings",
        }
    ]
    books_same_line = {
        ("player-a", "points", "over", 10.5): [
            {"book": "draftkings", "american": -110, "line": 10.5},
            {"book": "underdog", "american": -105, "line": 10.5},
        ]
    }
    rows = price_bets(
        runs,
        quotes,
        books_same_line=books_same_line,
        out_keys=set(),
        engine_stats=runs.stats,
        score_targeted=False,
        stale_books=set(),
        home_abbrev="BOS",
        away_abbrev="NYK",
    )
    assert rows[0]["best_price"]["book"] == "underdog"
    assert rows[0]["best_price"]["american"] == -105


def test_stale_book_is_left_out_of_best_price() -> None:
    runs = _runs()
    quotes = [
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "points",
            "side": "over",
            "line": 10.5,
            "american": -110,
            "book": "draftkings",
        }
    ]
    books_same_line = {
        ("player-a", "points", "over", 10.5): [
            {"book": "draftkings", "american": -110, "line": 10.5},
            {"book": "fanduel", "american": 150, "line": 10.5},
        ]
    }
    rows = price_bets(
        runs,
        quotes,
        books_same_line=books_same_line,
        out_keys=set(),
        engine_stats=runs.stats,
        score_targeted=False,
        stale_books={"fanduel"},
        home_abbrev="BOS",
        away_abbrev="NYK",
    )
    assert rows[0]["best_price"]["book"] == "draftkings"


def _calibrated_over(chance: float, a: float, b: float) -> float:
    logit = np.log(chance / (1 - chance))
    return float(1 / (1 + np.exp(-(a + b * logit))))


def _prop_quote(*, side: str, line: float, stat: str = "points", american: int = -110) -> dict:
    return {
        "kind": "prop",
        "player_key": "player-a",
        "player_name": "Player A",
        "stat": stat,
        "side": side,
        "line": line,
        "american": american,
        "book": "draftkings",
    }


def _price(runs, quote):
    return price_bets(
        runs,
        [quote],
        books_same_line={},
        out_keys=set(),
        engine_stats=runs.stats,
        score_targeted=False,
        stale_books=set(),
        home_abbrev="BOS",
        away_abbrev="NYK",
    )


def test_calibrated_over_uses_corrected_win_and_loss(monkeypatch) -> None:
    from app.domains.nba.simulation import bets

    monkeypatch.setattr(bets, "_PROP_CALIBRATION", {"points": [-0.2, 0.8]})
    # Player A points: 20, 22, 18, 21. Over 19.5 hits 3 of 4.
    rows = _price(_runs(), _prop_quote(side="over", line=19.5))
    over = _calibrated_over(0.75, -0.2, 0.8)
    assert rows[0]["win"] == pytest.approx(over)
    assert rows[0]["loss"] == pytest.approx(1 - over)
    assert rows[0]["push"] == 0
    assert rows[0]["simulated"] == pytest.approx(over)
    decimal = american_to_decimal(-110)
    assert rows[0]["ev"] == pytest.approx(expected_value(win=over, loss=1 - over, decimal_odds=decimal))


def test_calibrated_under_is_one_minus_corrected_over(monkeypatch) -> None:
    from app.domains.nba.simulation import bets

    monkeypatch.setattr(bets, "_PROP_CALIBRATION", {"points": [-0.2, 0.8]})
    # Under 21.5 hits 3 of 4, so the raw over chance among decided bets is 0.25.
    rows = _price(_runs(), _prop_quote(side="under", line=21.5))
    over = _calibrated_over(0.25, -0.2, 0.8)
    assert rows[0]["win"] == pytest.approx(1 - over)
    assert rows[0]["loss"] == pytest.approx(over)
    assert rows[0]["simulated"] == pytest.approx(1 - over)


def test_calibration_leaves_the_push_share(monkeypatch) -> None:
    from app.domains.nba.simulation import bets

    monkeypatch.setattr(bets, "_PROP_CALIBRATION", {"points": [-0.2, 0.8]})
    # Over 21: one win, one push, two losses. Decided over chance is 1/3.
    rows = _price(_runs(), _prop_quote(side="over", line=21, american=400))
    over = _calibrated_over(1 / 3, -0.2, 0.8)
    decided = 0.75
    assert rows[0]["push"] == pytest.approx(0.25)
    assert rows[0]["win"] == pytest.approx(over * decided)
    assert rows[0]["loss"] == pytest.approx((1 - over) * decided)
    assert rows[0]["simulated"] == pytest.approx(over)


def test_stat_without_calibration_keeps_raw_chances(monkeypatch) -> None:
    from app.domains.nba.simulation import bets

    monkeypatch.setattr(bets, "_PROP_CALIBRATION", {"points": [-0.2, 0.8]})
    rows = _price(_runs(), _prop_quote(side="over", line=4.5, stat="rebounds"))
    # Rebounds: 5, 6, 4, 5. Over 4.5 hits 3 of 4.
    assert rows[0]["win"] == pytest.approx(0.75)
    assert rows[0]["simulated"] == pytest.approx(0.75)


def test_ev_error_matches_repeated_samples() -> None:
    from app.domains.nba.simulation.bets import ev_error

    decimal = american_to_decimal(-110)
    rng = np.random.default_rng(1)
    wins = rng.binomial(10_000, 0.53, size=4_000) / 10_000
    samples = [expected_value(win=w, loss=1 - w, decimal_odds=decimal) for w in wins]
    error = ev_error(win=0.53, loss=0.47, decimal_odds=decimal, games=10_000)
    assert abs(error - 1.96 * float(np.std(samples))) < 0.001
    # A push returns the stake, so more pushes mean less swing.
    assert ev_error(win=0.4, loss=0.4, decimal_odds=decimal, games=10_000) < error
