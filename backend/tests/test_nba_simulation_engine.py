"""Engine slot: modes, placeholder contract, and result checks."""

from __future__ import annotations

import numpy as np
import pytest

from app.core.config import parse_simulation_engine
from app.domains.nba.simulation.engine import (
    GameSetup,
    PlayerSetup,
    ScoreTarget,
    SimulationRuns,
    validate_runs,
)
from app.domains.nba.simulation.placeholder import PlaceholderEngine
from app.domains.nba.simulation.service import load_engine


def _player(
    key: str,
    *,
    team: str,
    minutes: float,
    pts: float = 10.0,
    reb: float = 4.0,
    ast: float = 3.0,
    fg3m: float = 1.0,
    starter: bool = True,
) -> PlayerSetup:
    return PlayerSetup(
        key=key,
        name=key,
        position="G",
        starter=starter,
        minutes=minutes,
        team=team,  # type: ignore[arg-type]
        season_minutes=minutes or 20.0,
        season={"points": pts, "rebounds": reb, "assists": ast, "threes": fg3m},
    )


def _setup(*, score: ScoreTarget | None = None, out_key: str | None = None) -> GameSetup:
    away = [
        _player("away-1", team="away", minutes=36, pts=24),
        _player("away-2", team="away", minutes=34, pts=18),
        _player("away-3", team="away", minutes=32, pts=14),
        _player("away-4", team="away", minutes=28, pts=10),
        _player("away-5", team="away", minutes=26, pts=8),
        _player("away-6", team="away", minutes=24, pts=7, starter=False),
        _player("away-7", team="away", minutes=22, pts=6, starter=False),
        _player("away-8", team="away", minutes=20, pts=5, starter=False),
        _player("away-9", team="away", minutes=18, pts=4, starter=False),
    ]
    home = [
        _player("home-1", team="home", minutes=36, pts=26),
        _player("home-2", team="home", minutes=34, pts=16),
        _player("home-3", team="home", minutes=32, pts=15),
        _player("home-4", team="home", minutes=28, pts=11),
        _player("home-5", team="home", minutes=26, pts=9),
        _player("home-6", team="home", minutes=24, pts=7, starter=False),
        _player("home-7", team="home", minutes=22, pts=6, starter=False),
        _player("home-8", team="home", minutes=20, pts=5, starter=False),
        _player("home-9", team="home", minutes=18, pts=4, starter=False),
    ]
    players = away + home
    if out_key:
        players = [
            player if player.key != out_key else player.__class__(**{**player.__dict__, "minutes": 0})
            for player in players
        ]
    return GameSetup(
        event_id="401810001",
        away_abbrev="NYK",
        home_abbrev="BOS",
        players=tuple(players),
        score_target=score,
    )


def test_parse_simulation_engine_defaults_to_off() -> None:
    assert parse_simulation_engine(None) == "off"
    assert parse_simulation_engine("") == "off"
    assert parse_simulation_engine("off") == "off"
    assert parse_simulation_engine("placeholder") == "placeholder"
    assert parse_simulation_engine("nba_v1") == "nba_v1"


def test_parse_simulation_engine_rejects_unknown() -> None:
    with pytest.raises(RuntimeError, match="Unknown SIMULATION_ENGINE"):
        parse_simulation_engine("real-nba")


def test_load_engine_off_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.domains.nba.simulation.service.SIMULATION_ENGINE", "off")
    assert load_engine() is None


def test_load_engine_nba_v1_starts_when_the_service_is_down(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.domains.nba.simulation.service.SIMULATION_ENGINE", "nba_v1")
    monkeypatch.setenv("SIMULATION_ENGINE_URL", "http://127.0.0.1:1")
    engine = load_engine()
    assert engine is not None
    assert engine.name == "nba_v1"
    assert engine.is_placeholder is False


def test_load_engine_placeholder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.domains.nba.simulation.service.SIMULATION_ENGINE", "placeholder"
    )
    engine = load_engine()
    assert engine is not None
    assert engine.name == "placeholder"
    assert engine.is_placeholder is True
    assert engine.supports_score_target is True
    assert "points" in engine.stats


def test_placeholder_same_seed_same_result() -> None:
    engine = PlaceholderEngine()
    setup = _setup()
    first = engine.simulate(setup, runs=200, seed=7)
    second = engine.simulate(setup, runs=200, seed=7)
    np.testing.assert_array_equal(first.team_score, second.team_score)
    np.testing.assert_array_equal(first.player_stats, second.player_stats)


def test_placeholder_points_add_up_every_run() -> None:
    engine = PlaceholderEngine()
    setup = _setup()
    result = engine.simulate(setup, runs=300, seed=3)
    validate_runs(setup, engine, result)
    points = result.stats.index("points")
    away_idx = [i for i, player in enumerate(setup.players) if player.team == "away"]
    home_idx = [i for i, player in enumerate(setup.players) if player.team == "home"]
    away_pts = result.player_stats[:, away_idx, points].sum(axis=1)
    home_pts = result.player_stats[:, home_idx, points].sum(axis=1)
    np.testing.assert_array_equal(away_pts, result.team_score[:, 0])
    np.testing.assert_array_equal(home_pts, result.team_score[:, 1])


def test_placeholder_out_player_has_no_stats() -> None:
    engine = PlaceholderEngine()
    setup = _setup(out_key="home-1")
    result = engine.simulate(setup, runs=100, seed=1)
    index = result.player_keys.index("home-1")
    assert np.all(result.player_stats[:, index, :] == 0)


def test_placeholder_minutes_move_the_numbers() -> None:
    engine = PlaceholderEngine()
    full = engine.simulate(_setup(), runs=400, seed=11)
    reduced_players = []
    for player in _setup().players:
        minutes = 12.0 if player.key == "home-1" else player.minutes
        reduced_players.append(
            PlayerSetup(**{**player.__dict__, "minutes": minutes})
        )
    reduced = engine.simulate(
        GameSetup(
            event_id="401810001",
            away_abbrev="NYK",
            home_abbrev="BOS",
            players=tuple(reduced_players),
            score_target=None,
        ),
        runs=400,
        seed=11,
    )
    assert reduced.team_score[:, 1].mean() < full.team_score[:, 1].mean() - 3


def test_placeholder_score_target_lands_within_half_point() -> None:
    engine = PlaceholderEngine()
    target = ScoreTarget(home_margin=-8, total=228)
    result = engine.simulate(_setup(score=target), runs=2000, seed=5)
    margin = result.team_score[:, 1] - result.team_score[:, 0]
    total = result.team_score.sum(axis=1)
    assert abs(float(margin.mean()) - (-8)) <= 0.5
    assert abs(float(total.mean()) - 228) <= 0.5


def test_validate_runs_allows_garbage_time_for_a_bench_player() -> None:
    engine = PlaceholderEngine()
    setup = _setup()
    players = []
    for player in setup.players:
        if player.key == "home-9":
            players.append(PlayerSetup(**{**player.__dict__, "minutes": 0.0, "out": False}))
        else:
            players.append(player)
    setup = GameSetup(
        event_id=setup.event_id,
        away_abbrev=setup.away_abbrev,
        home_abbrev=setup.home_abbrev,
        players=tuple(players),
    )
    result = engine.simulate(setup, runs=20, seed=2)
    index = result.player_keys.index("home-9")
    stats = result.player_stats.copy()
    stats[0, index, 0] = 2
    scores = result.team_score.copy()
    scores[0, 1] = int(scores[0, 1]) + 2
    patched = SimulationRuns(
        team_score=scores,
        player_stats=stats,
        player_keys=result.player_keys,
        stats=result.stats,
        player_minutes=np.zeros((20, len(setup.players)), dtype=np.float32),
    )
    validate_runs(setup, engine, patched)


def test_validate_runs_rejects_stats_for_an_out_player() -> None:
    engine = PlaceholderEngine()
    setup = _setup()
    players = [
        PlayerSetup(**{**player.__dict__, "minutes": 0.0, "out": True})
        if player.key == "home-1"
        else player
        for player in setup.players
    ]
    setup = GameSetup(
        event_id=setup.event_id,
        away_abbrev=setup.away_abbrev,
        home_abbrev=setup.home_abbrev,
        players=tuple(players),
    )
    result = engine.simulate(_setup(), runs=10, seed=1)
    stats = result.player_stats.copy()
    index = result.player_keys.index("home-1")
    stats[:, index, 0] = 4
    bad = SimulationRuns(
        team_score=result.team_score,
        player_stats=stats,
        player_keys=result.player_keys,
        stats=result.stats,
    )
    with pytest.raises(ValueError, match="out"):
        validate_runs(setup, engine, bad)


def test_validate_runs_rejects_wrong_shape() -> None:
    engine = PlaceholderEngine()
    setup = _setup()
    bad = SimulationRuns(
        team_score=np.zeros((10, 3), dtype=np.int16),
        player_stats=np.zeros((10, len(setup.players), len(engine.stats)), dtype=np.int16),
        player_keys=tuple(player.key for player in setup.players),
        stats=engine.stats,
    )
    with pytest.raises(ValueError, match="shape"):
        validate_runs(setup, engine, bad)
