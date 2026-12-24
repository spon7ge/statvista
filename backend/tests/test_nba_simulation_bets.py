"""EV is settled from SimulationRuns and real prices."""

from __future__ import annotations

import numpy as np

from app.domains.nba.simulation.bets import (
    american_to_decimal,
    expected_value,
    price_bets,
    settle_line,
)
from app.domains.nba.simulation.engine import SimulationRuns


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
