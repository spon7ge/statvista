"""The only engine contract the rest of the simulation code knows."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

import numpy as np

TeamSide = Literal["away", "home"]


@dataclass(frozen=True)
class PlayerSetup:
    key: str
    name: str
    position: str | None
    starter: bool
    minutes: float
    team: TeamSide
    season_minutes: float
    season: dict[str, float]
    out: bool = False
    gtd: bool = False
    injury_status: str | None = None


@dataclass(frozen=True)
class ScoreTarget:
    home_margin: float
    total: float


@dataclass(frozen=True)
class GameSetup:
    event_id: str
    away_abbrev: str
    home_abbrev: str
    players: tuple[PlayerSetup, ...]
    score_target: ScoreTarget | None = None
    game_date: str | None = None
    market_margin: float | None = None
    market_total: float | None = None
    locked_minutes: dict[str, float] = field(default_factory=dict)
    score_mode: Literal["vegas", "model", "custom"] | None = None


@dataclass(frozen=True)
class SimulationRuns:
    team_score: np.ndarray
    player_stats: np.ndarray
    player_keys: tuple[str, ...]
    stats: tuple[str, ...]
    player_minutes: np.ndarray | None = None
    data_date: str | None = None
    unmatched: tuple[str, ...] = ()


class SimulationEngine(Protocol):
    name: str
    version: str
    is_placeholder: bool
    stats: tuple[str, ...]
    supports_score_target: bool
    uses_market_lines: bool
    default_runs: int

    def simulate(self, setup: GameSetup, runs: int, seed: int) -> SimulationRuns: ...


def validate_runs(
    setup: GameSetup, engine: SimulationEngine, result: SimulationRuns
) -> None:
    """Reject a wrongly shaped engine result before it reaches EV or the page."""
    runs = int(result.team_score.shape[0]) if result.team_score.ndim == 2 else -1
    expected_players = tuple(player.key for player in setup.players)
    if result.team_score.shape != (runs, 2):
        raise ValueError("team_score shape must be [runs, 2]")
    if result.player_stats.shape != (runs, len(setup.players), len(engine.stats)):
        raise ValueError("player_stats shape must be [runs, players, stats]")
    if result.player_keys != expected_players:
        raise ValueError("player_keys must match the setup order")
    if result.stats != engine.stats:
        raise ValueError("stats must match the engine")
    if not np.issubdtype(result.team_score.dtype, np.integer):
        raise ValueError("team_score must be integers")
    if not np.issubdtype(result.player_stats.dtype, np.integer):
        raise ValueError("player_stats must be integers")
    if result.player_minutes is not None and result.player_minutes.shape != (
        runs,
        len(setup.players),
    ):
        raise ValueError("player_minutes shape must be [runs, players]")
    if "points" not in result.stats:
        raise ValueError("engine stats must include points")
    for i, player in enumerate(setup.players):
        if player.out and np.any(result.player_stats[:, i, :] != 0):
            raise ValueError("players who are out must have no stats")
        if (
            player.out
            and result.player_minutes is not None
            and np.any(result.player_minutes[:, i] != 0)
        ):
            raise ValueError("players who are out must have no stats")
    points = result.stats.index("points")
    for side, column in (("away", 0), ("home", 1)):
        indexes = [i for i, player in enumerate(setup.players) if player.team == side]
        summed = result.player_stats[:, indexes, points].sum(axis=1)
        if not np.array_equal(summed, result.team_score[:, column]):
            raise ValueError("player points must add up to the team score")
