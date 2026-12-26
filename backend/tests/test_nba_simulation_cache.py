"""Identical runs share one simulation, and a finished run is served without a slot."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.domains.nba.simulation import service
from app.domains.nba.simulation.engine import GameSetup, PlayerSetup
from app.domains.nba.simulation.placeholder import PlaceholderEngine


@pytest.fixture(autouse=True)
def _clear():
    service.clear_simulation_cache()
    yield
    service.clear_simulation_cache()


def _setup(total: float = 220.5) -> GameSetup:
    season = {"points": 12.0, "rebounds": 4.0, "assists": 3.0, "threes": 1.0}
    players = tuple(
        PlayerSetup(
            key=f"{team} {n}",
            name=f"{team} {n}",
            position="G",
            starter=True,
            minutes=48.0,
            team=team,
            season_minutes=30.0,
            season=season,
        )
        for team in ("away", "home")
        for n in range(5)
    )
    return GameSetup(
        event_id="401810001",
        away_abbrev="CHI",
        home_abbrev="ORL",
        players=players,
        score_target=None,
        market_total=total,
    )


class _SlowEngine(PlaceholderEngine):
    def __init__(self) -> None:
        super().__init__()
        self.calls = 0
        self.guard = threading.Lock()

    def simulate(self, setup, runs, seed):
        with self.guard:
            self.calls += 1
        time.sleep(0.2)
        return super().simulate(setup, runs, seed)


def test_identical_runs_at_once_simulate_once():
    engine = _SlowEngine()
    with ThreadPoolExecutor(4) as pool:
        jobs = [
            pool.submit(service.run_simulation, _setup(), engine=engine, runs=50)
            for _ in range(4)
        ]
        ids = {job.result()["run_id"] for job in jobs}
    assert engine.calls == 1
    assert len(ids) == 1
    assert service._key_locks == {}


def test_cached_run_never_simulates_and_a_new_line_misses():
    engine = _SlowEngine()
    assert service.cached_run(_setup(), engine=engine, runs=50) is None
    done = service.run_simulation(_setup(), engine=engine, runs=50)
    assert service.cached_run(_setup(), engine=engine, runs=50) == done
    assert service.cached_run(_setup(221.5), engine=engine, runs=50) is None
    assert engine.calls == 1


def test_a_failed_run_releases_the_next_one():
    class Broken(PlaceholderEngine):
        def simulate(self, setup, runs, seed):
            raise ValueError("bad shape")

    for _ in range(2):
        with pytest.raises(service.SimulationError):
            service.run_simulation(_setup(), engine=Broken(), runs=50)
    assert service._key_locks == {}
