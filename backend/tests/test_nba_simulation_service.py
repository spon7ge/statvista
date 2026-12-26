"""Minutes, validation, cache, and a fake engine through the service."""

from __future__ import annotations

import numpy as np
import pytest

from app.domains.nba.simulation.engine import GameSetup, PlayerSetup, SimulationRuns
from app.domains.nba.simulation.service import (
    SimulationError,
    allocate_minutes,
    clear_simulation_cache,
    default_rotation,
    run_simulation,
)


def _roster_player(
    key: str,
    *,
    minutes: float,
    starter: bool = False,
    injury: str | None = None,
) -> dict:
    return {
        "key": key,
        "name": key,
        "position": "G",
        "starter": starter,
        "gtd": False,
        "injury_status": injury,
        "recent_minutes": minutes,
        "season": {"points": 10.0, "rebounds": 4.0, "assists": 3.0, "threes": 1.0},
        "season_minutes": minutes,
    }


def _team(prefix: str) -> list[dict]:
    players = [
        _roster_player(f"{prefix}-s{i}", minutes=32 - i, starter=True) for i in range(5)
    ]
    players += [
        _roster_player(f"{prefix}-b{i}", minutes=18 - i, starter=False) for i in range(5)
    ]
    players += [
        _roster_player(f"{prefix}-deep{i}", minutes=6, starter=False) for i in range(3)
    ]
    players.append(
        _roster_player(f"{prefix}-out", minutes=28, starter=False, injury="Out")
    )
    return players


def test_default_rotation_caps_at_ten_and_sits_the_rest() -> None:
    rotation = default_rotation(_team("away"))
    active = [row for row in rotation if row["minutes"] > 0]
    bench = [row for row in rotation if row["minutes"] == 0]
    assert len(active) == 10
    assert all(row["key"].startswith("away-deep") or row["key"] == "away-out" for row in bench)
    assert next(row for row in rotation if row["key"] == "away-out")["minutes"] == 0
    assert abs(sum(row["minutes"] for row in active) - 240) < 1e-6


def test_each_team_totals_240_after_a_locked_change() -> None:
    rotation = default_rotation(_team("home"))
    locked = {rotation[0]["key"]: 40.0}
    allocated = allocate_minutes(rotation, locked)
    assert allocated[rotation[0]["key"]] == 40.0
    assert abs(sum(allocated.values()) - 240) < 1e-6
    assert all(minutes <= 48 for minutes in allocated.values())


def test_allocate_rejects_impossible_setups() -> None:
    rotation = default_rotation(_team("away"))
    with pytest.raises(SimulationError) as unknown:
        allocate_minutes(rotation, {"nobody": 20})
    assert unknown.value.status_code == 422

    with pytest.raises(SimulationError) as over:
        allocate_minutes(rotation, {rotation[0]["key"]: 50})
    assert over.value.status_code == 422

    locked = {row["key"]: 40.0 for row in rotation[:7]}
    with pytest.raises(SimulationError) as too_many:
        allocate_minutes(rotation, locked)
    assert too_many.value.status_code == 422

    outs = {row["key"]: 0.0 for row in rotation[:6]}
    with pytest.raises(SimulationError) as too_few:
        allocate_minutes(rotation, outs)
    assert too_few.value.status_code == 422


class FakeEngine:
    name = "fake"
    version = "test"
    is_placeholder = False
    stats = ("points", "rebounds", "assists", "threes")
    supports_score_target = True

    def __init__(self) -> None:
        self.calls = 0

    def simulate(self, setup: GameSetup, runs: int, seed: int) -> SimulationRuns:
        self.calls += 1
        n = len(setup.players)
        stats = np.zeros((runs, n, 4), dtype=np.int16)
        scores = np.zeros((runs, 2), dtype=np.int16)
        for i, player in enumerate(setup.players):
            if player.minutes <= 0:
                continue
            stats[:, i, 0] = 10
            stats[:, i, 1] = 4
            stats[:, i, 2] = 3
            stats[:, i, 3] = 1
        for i, player in enumerate(setup.players):
            side = 0 if player.team == "away" else 1
            scores[:, side] += stats[:, i, 0]
        return SimulationRuns(
            team_score=scores,
            player_stats=stats,
            player_keys=tuple(player.key for player in setup.players),
            stats=self.stats,
        )


def _setup_from_rotation() -> GameSetup:
    players = []
    for side, prefix in (("away", "NYK"), ("home", "BOS")):
        for row in default_rotation(_team(prefix)):
            players.append(
                PlayerSetup(
                    key=row["key"],
                    name=row["name"],
                    position=row["position"],
                    starter=row["starter"],
                    minutes=row["minutes"],
                    team=side,  # type: ignore[arg-type]
                    season_minutes=row["season_minutes"],
                    season=row["season"],
                )
            )
    return GameSetup(
        event_id="401810001",
        away_abbrev="NYK",
        home_abbrev="BOS",
        players=tuple(players),
        score_target=None,
    )


def test_fake_engine_passes_through_service() -> None:
    clear_simulation_cache()
    engine = FakeEngine()
    setup = _setup_from_rotation()
    result = run_simulation(setup, engine=engine, runs=20, seed=1, lineup_token="a")
    assert engine.calls == 1
    assert result["engine"]["mode"] == "fake"
    assert result["engine"]["is_placeholder"] is False
    assert result["runs"] == 20
    assert result["box_score"]


def test_cache_key_changes_with_market_date_and_engine_version() -> None:
    from app.domains.nba.simulation.service import _cache_key

    engine = FakeEngine()
    setup = _setup_from_rotation()
    base = GameSetup(
        event_id=setup.event_id,
        away_abbrev=setup.away_abbrev,
        home_abbrev=setup.home_abbrev,
        players=setup.players,
        game_date="2026-12-25",
        market_margin=4.5,
        market_total=219.5,
    )
    first = _cache_key(base, engine, 20, "a")
    moved = GameSetup(
        event_id=base.event_id,
        away_abbrev=base.away_abbrev,
        home_abbrev=base.home_abbrev,
        players=base.players,
        game_date=base.game_date,
        market_margin=6.5,
        market_total=base.market_total,
    )
    assert _cache_key(moved, engine, 20, "a") != first
    later = GameSetup(
        event_id=base.event_id,
        away_abbrev=base.away_abbrev,
        home_abbrev=base.home_abbrev,
        players=base.players,
        game_date="2026-12-26",
        market_margin=base.market_margin,
        market_total=base.market_total,
    )
    assert _cache_key(later, engine, 20, "a") != first
    engine.version = "other"
    assert _cache_key(base, engine, 20, "a") != first
    engine.version = "v1"
    engine.data_date = "2026-12-13"
    dated = _cache_key(base, engine, 20, "a")
    engine.data_date = "2026-12-25"
    assert _cache_key(base, engine, 20, "a") != dated


def test_switching_books_does_not_call_the_engine_again() -> None:
    clear_simulation_cache()
    engine = FakeEngine()
    setup = _setup_from_rotation()
    first = run_simulation(setup, engine=engine, runs=20, seed=1, lineup_token="a")
    second = run_simulation(setup, engine=engine, runs=20, seed=1, lineup_token="a")
    assert engine.calls == 1
    assert first["run_id"] == second["run_id"]
