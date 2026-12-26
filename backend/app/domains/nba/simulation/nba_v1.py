"""HTTP client for the nba_v1 simulation service. The API never imports the engine."""

from __future__ import annotations

import io
import logging
import os
from typing import Any

import httpx
import numpy as np

from app.core.config import SIMULATION_ENGINE_URL
from app.domains.nba.simulation.engine import GameSetup, SimulationRuns

logger = logging.getLogger(__name__)

_STATS = ("points", "rebounds", "assists", "threes")
UNAVAILABLE = "Simulations are temporarily unavailable."


class SimulationServiceError(Exception):
    """The real engine failed. Callers must not substitute placeholder numbers."""


class NbaV1Engine:
    name = "nba_v1"
    version = "nba_v1"
    is_placeholder = False
    stats = _STATS
    supports_score_target = True
    uses_market_lines = True
    default_runs = 10_000
    data_date: str | None = None
    data_stale = False

    def __init__(self, base_url: str | None = None, timeout: float = 420.0) -> None:
        self.base_url = (base_url or os.environ.get("SIMULATION_ENGINE_URL") or SIMULATION_ENGINE_URL).rstrip("/")
        self.timeout = timeout
        self._refresh_health()

    def _refresh_health(self) -> None:
        try:
            response = httpx.get(f"{self.base_url}/health", timeout=2.0)
            if response.status_code != 200:
                return
            payload = response.json()
            self.data_date = payload.get("data_date")
            self.data_stale = bool(payload.get("data_stale"))
            if payload.get("version"):
                self.version = str(payload["version"])
        except httpx.HTTPError:
            logger.warning("nba_v1 health check failed")

    def default_minutes(self, setup: GameSetup) -> dict[str, float] | None:
        try:
            response = httpx.post(
                f"{self.base_url}/minutes",
                json=_payload(setup, runs=1, seed=1),
                timeout=30.0,
            )
        except httpx.HTTPError as exc:
            raise SimulationServiceError(UNAVAILABLE) from exc
        if response.status_code != 200:
            raise SimulationServiceError(UNAVAILABLE)
        body = response.json()
        minutes = body.get("minutes") or {}
        if body.get("unmatched"):
            logger.warning("unmatched simulation players: %s", body["unmatched"])
        if body.get("data_date"):
            self.data_date = body["data_date"]
        if body.get("version"):
            self.version = str(body["version"])
        return {str(key): float(value) for key, value in minutes.items()}

    def simulate(self, setup: GameSetup, runs: int, seed: int) -> SimulationRuns:
        self._refresh_health()
        try:
            response = httpx.post(
                f"{self.base_url}/simulate",
                json=_payload(setup, runs=runs, seed=seed),
                timeout=self.timeout,
            )
        except httpx.TimeoutException as exc:
            raise SimulationServiceError(UNAVAILABLE) from exc
        except httpx.HTTPError as exc:
            raise SimulationServiceError(UNAVAILABLE) from exc
        if response.status_code != 200:
            raise SimulationServiceError(UNAVAILABLE)
        try:
            packed = np.load(io.BytesIO(response.content), allow_pickle=False)
            team = np.asarray(packed["team_score"])
            stats = np.asarray(packed["player_stats"])
            minutes = np.asarray(packed["player_minutes"])
            keys = tuple(str(key) for key in packed["player_keys"].tolist())
            stat_names = tuple(str(name) for name in packed["stats"].tolist())
            data_date = str(packed["data_date"].tolist()[0]) or None
            unmatched = tuple(str(name) for name in packed["unmatched"].tolist() if str(name))
            if "version" in packed:
                version = str(packed["version"].tolist()[0])
                if version:
                    self.version = version
        except Exception as exc:
            raise SimulationServiceError("Simulation returned a bad result") from exc
        if data_date:
            self.data_date = data_date
        if unmatched:
            logger.warning("unmatched simulation players: %s", unmatched)
        if team.shape != (runs, 2) or stats.shape != (runs, len(setup.players), len(self.stats)):
            raise SimulationServiceError("Simulation returned a bad result")
        return SimulationRuns(
            team_score=team.astype(np.int16, copy=False),
            player_stats=stats.astype(np.int16, copy=False),
            player_keys=keys,
            stats=stat_names,
            player_minutes=minutes.astype(np.float32, copy=False),
            data_date=data_date,
            unmatched=unmatched,
        )


def _payload(setup: GameSetup, *, runs: int, seed: int) -> dict[str, Any]:
    score = None
    if setup.score_target is not None:
        score = {
            "home_margin": setup.score_target.home_margin,
            "total": setup.score_target.total,
        }
    return {
        "game_date": setup.game_date,
        "home": setup.home_abbrev,
        "away": setup.away_abbrev,
        "market_margin": setup.market_margin,
        "market_total": setup.market_total,
        "score_target": score,
        "runs": runs,
        "seed": seed,
        "locked_minutes": dict(setup.locked_minutes),
        "players": [
            {
                "key": player.key,
                "name": player.name,
                "team": player.team,
                "starter": player.starter,
                "gtd": player.gtd,
                "injury_status": player.injury_status,
                "out": player.out,
                "position": player.position,
            }
            for player in setup.players
        ],
    }
