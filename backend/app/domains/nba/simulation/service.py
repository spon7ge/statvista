"""Minutes, engine dispatch, result cache, and run summaries."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
import uuid
from collections import OrderedDict
from contextlib import contextmanager
from typing import Any

import numpy as np

from app.core.config import SIMULATION_CUSTOM_RUNS, SIMULATION_ENGINE, SIMULATION_GAME_BETS
from app.domains.nba.simulation.engine import (
    GameSetup,
    PlayerSetup,
    ScoreTarget,
    SimulationEngine,
    SimulationRuns,
    validate_runs,
)
from app.domains.nba.simulation.nba_v1 import NbaV1Engine, SimulationServiceError
from app.domains.nba.simulation.placeholder import PlaceholderEngine

logger = logging.getLogger(__name__)

TEAM_MINUTES = 240.0
MAX_PLAYER_MINUTES = 48.0
ROTATION_SIZE = 10
# The cache key holds the lineup, line, engine and data date, so an old entry is
# never wrong. The limit only frees memory: a 2,000-game run is about 1 MB.
RUN_TTL_SECONDS = 6 * 60 * 60
MAX_CACHED_RUNS = 20
DEFAULT_RUNS = 10_000
UNAVAILABLE = "Simulations are temporarily unavailable."

_cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
_by_key: dict[str, str] = {}
_cache_lock = threading.RLock()
_key_locks: dict[str, tuple[threading.Lock, int]] = {}


class SimulationError(Exception):
    def __init__(self, detail: str, *, status_code: int) -> None:
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


_health_snapshot: dict[str, Any] | None = None
_health_engine: SimulationEngine | None = None


def _engine_fields(engine: SimulationEngine | None) -> dict[str, Any]:
    if engine is None:
        packed = {
            "mode": "off",
            "is_placeholder": False,
            "supports_score_target": False,
            "uses_market_lines": False,
            "runs": DEFAULT_RUNS,
            "data_date": None,
            "data_stale": False,
        }
    else:
        packed = {
            "mode": engine.name,
            "is_placeholder": engine.is_placeholder,
            "supports_score_target": engine.supports_score_target,
            "uses_market_lines": bool(getattr(engine, "uses_market_lines", False)),
            "runs": int(getattr(engine, "default_runs", DEFAULT_RUNS)),
            "data_date": getattr(engine, "data_date", None),
            "data_stale": bool(getattr(engine, "data_stale", False)),
        }
    packed["custom_runs"] = bool(SIMULATION_CUSTOM_RUNS)
    packed["game_bets"] = bool(SIMULATION_GAME_BETS)
    return packed


def refresh_engine_health() -> dict[str, Any]:
    """Ask the engine for health and keep the last answer for visitor routes."""
    global _health_snapshot, _health_engine
    engine = load_engine()
    _health_engine = engine
    if engine is not None and hasattr(engine, "_refresh_health"):
        engine._refresh_health()
    _health_snapshot = _engine_fields(engine)
    return dict(_health_snapshot)


def visitor_engine_info() -> dict[str, Any]:
    """Last saved health. Never contacts the engine."""
    if _health_snapshot is not None:
        packed = dict(_health_snapshot)
        packed["custom_runs"] = bool(SIMULATION_CUSTOM_RUNS)
        packed["game_bets"] = bool(SIMULATION_GAME_BETS)
        return packed
    return _engine_fields(None if SIMULATION_ENGINE == "off" else _health_engine)


def visitor_engine() -> SimulationEngine | None:
    """The engine instance last refreshed by the loop. Never contacts health."""
    return _health_engine


def engine_info() -> dict[str, Any]:
    engine = load_engine()
    if engine is not None and hasattr(engine, "_refresh_health"):
        engine._refresh_health()
    packed = _engine_fields(engine)
    return packed


def load_engine() -> SimulationEngine | None:
    if SIMULATION_ENGINE == "off":
        return None
    if SIMULATION_ENGINE == "placeholder":
        return PlaceholderEngine()
    if SIMULATION_ENGINE == "nba_v1":
        return NbaV1Engine()
    raise RuntimeError(f"Unknown SIMULATION_ENGINE={SIMULATION_ENGINE!r}")


def is_out(injury_status: str | None) -> bool:
    text = str(injury_status or "").strip().casefold()
    return text == "out" or text.startswith("out ")


def default_rotation(players: list[dict[str, Any]]) -> list[dict[str, Any]]:
    available = [row for row in players if not is_out(row.get("injury_status"))]
    starters = [row for row in available if row.get("starter")]
    rest = sorted(
        [row for row in available if not row.get("starter")],
        key=lambda row: float(row.get("recent_minutes") or 0),
        reverse=True,
    )
    chosen: list[dict[str, Any]] = []
    for row in starters + rest:
        if len(chosen) >= ROTATION_SIZE:
            break
        chosen.append(row)
    weights = [max(float(row.get("recent_minutes") or 0), 1.0) for row in chosen]
    scaled = _scale_weights(chosen, weights, TEAM_MINUTES)
    chosen_keys = {row["key"] for row in chosen}
    out: list[dict[str, Any]] = []
    for row in players:
        minutes = 0.0 if is_out(row.get("injury_status")) else scaled.get(row["key"], 0.0)
        if row["key"] not in chosen_keys:
            minutes = 0.0
        packed = dict(row)
        packed["minutes"] = minutes
        packed["default_minutes"] = minutes
        packed["in_rotation"] = minutes > 0
        out.append(packed)
    return out


def allocate_minutes(
    rotation: list[dict[str, Any]], locked: dict[str, float]
) -> dict[str, float]:
    known = {row["key"] for row in rotation}
    for key, minutes in locked.items():
        if key not in known:
            raise SimulationError(f"unknown player: {key}", status_code=422)
        if minutes < 0 or minutes > MAX_PLAYER_MINUTES:
            raise SimulationError("minutes must be between 0 and 48", status_code=422)
    current = {row["key"]: float(row.get("minutes") or 0) for row in rotation}
    current.update({key: float(value) for key, value in locked.items()})
    active = {key: minutes for key, minutes in current.items() if minutes > 0}
    if len(active) < 5:
        raise SimulationError("fewer than 5 available players", status_code=422)
    locked_active = {
        key: float(locked[key]) for key in locked if float(locked[key]) > 0
    }
    locked_sum = sum(locked_active.values())
    if locked_sum > TEAM_MINUTES:
        raise SimulationError("fixed minutes exceed 240", status_code=422)
    unlocked = [key for key in active if key not in locked]
    remaining = TEAM_MINUTES - locked_sum
    if not unlocked:
        if abs(locked_sum - TEAM_MINUTES) > 0.05:
            raise SimulationError("fixed minutes must total 240", status_code=422)
        return {key: (locked_active.get(key, 0.0) if key in active else 0.0) for key in current}
    weights = [max(active[key], 1.0) for key in unlocked]
    scaled = _scale_keys(unlocked, weights, remaining)
    result = {key: 0.0 for key in current}
    result.update(locked_active)
    result.update(scaled)
    if any(minutes > MAX_PLAYER_MINUTES + 1e-6 for minutes in result.values()):
        raise SimulationError("a player cannot exceed 48 minutes", status_code=422)
    if abs(sum(result.values()) - TEAM_MINUTES) > 0.05:
        raise SimulationError("team minutes must total 240", status_code=422)
    return result


def setup_players(setup: GameSetup) -> list[PlayerSetup]:
    return list(setup.players)


def cached_run(
    setup: GameSetup,
    *,
    engine: SimulationEngine,
    runs: int = DEFAULT_RUNS,
    lineup_token: str = "",
) -> dict[str, Any] | None:
    """The summary of a finished identical run, or None. Never simulates."""
    return _cached_summary(_cache_key(setup, engine, runs, lineup_token))


def _cached_summary(key: str) -> dict[str, Any] | None:
    with _cache_lock:
        _evict()
        existing = _by_key.get(key)
        if existing is None or existing not in _cache:
            return None
        stored = _cache[existing]
        stored["touched"] = time.monotonic()
        _cache.move_to_end(existing)
        return stored["summary"]


@contextmanager
def _one_at_a_time(key: str):
    """Hold identical runs back so the second one reads the first one's result."""
    with _cache_lock:
        lock, waiting = _key_locks.get(key, (threading.Lock(), 0))
        _key_locks[key] = (lock, waiting + 1)
    try:
        with lock:
            yield
    finally:
        with _cache_lock:
            lock, waiting = _key_locks[key]
            if waiting <= 1:
                _key_locks.pop(key)
            else:
                _key_locks[key] = (lock, waiting - 1)


def run_simulation(
    setup: GameSetup,
    *,
    engine: SimulationEngine,
    runs: int = DEFAULT_RUNS,
    seed: int | None = None,
    lineup_token: str = "",
) -> dict[str, Any]:
    key = _cache_key(setup, engine, runs, lineup_token)
    with _one_at_a_time(key):
        cached = _cached_summary(key)
        if cached is not None:
            return cached
        return _run_uncached(key, setup, engine, runs, seed)


def _run_uncached(
    key: str,
    setup: GameSetup,
    engine: SimulationEngine,
    runs: int,
    seed: int | None,
) -> dict[str, Any]:
    resolved_seed = seed if seed is not None else _seed_from_key(key)
    try:
        result = engine.simulate(setup, runs, resolved_seed)
        validate_runs(setup, engine, result)
    except SimulationServiceError as exc:
        raise SimulationError(str(exc) or UNAVAILABLE, status_code=503) from exc
    except ValueError as exc:
        logger.exception("simulation result failed validation")
        raise SimulationError("The simulation failed. Try again.", status_code=502) from exc
    run_id = uuid.uuid4().hex
    summary = _summarize(run_id, setup, engine, result)
    with _cache_lock:
        _store(run_id, key, setup, engine, result, summary)
    return summary


def cached_for_event(event_id: str) -> dict[str, Any] | None:
    with _cache_lock:
        _evict()
        found = None
        for stored in _cache.values():
            setup = stored.get("setup")
            if setup is not None and getattr(setup, "event_id", None) == event_id:
                found = stored
        return found


def get_run(run_id: str) -> dict[str, Any]:
    with _cache_lock:
        _evict()
        stored = _cache.get(run_id)
        if stored is not None:
            stored["touched"] = time.monotonic()
            return stored
    from app.domains.nba.simulation.store import saved_by_run

    saved = saved_by_run(run_id)
    if saved is None:
        raise SimulationError("run not found", status_code=404)
    saved["touched"] = time.monotonic()
    return saved


def game_box(run_id: str, n: int) -> dict[str, Any]:
    stored = get_run(run_id)
    result: SimulationRuns = stored["result"]
    if n < 0 or n >= result.team_score.shape[0]:
        raise SimulationError("game not found", status_code=404)
    setup: GameSetup = stored["setup"]
    players = []
    for index, player in enumerate(setup.players):
        stats = {
            name: int(result.player_stats[n, index, col])
            for col, name in enumerate(result.stats)
        }
        minutes = player.minutes
        if result.player_minutes is not None:
            minutes = float(result.player_minutes[n, index])
        players.append(
            {
                "key": player.key,
                "name": player.name,
                "team": player.team,
                "minutes": minutes,
                **stats,
            }
        )
    return {
        "run_id": run_id,
        "n": n,
        "away_score": int(result.team_score[n, 0]),
        "home_score": int(result.team_score[n, 1]),
        "players": players,
    }


def clear_simulation_cache() -> None:
    _cache.clear()
    _by_key.clear()


def _scale_weights(
    rows: list[dict[str, Any]], weights: list[float], total: float
) -> dict[str, float]:
    return _scale_keys([row["key"] for row in rows], weights, total)


def _scale_keys(keys: list[str], weights: list[float], total: float) -> dict[str, float]:
    if not keys:
        return {}
    raw = np.array(weights, dtype=np.float64)
    if raw.sum() <= 0:
        raw = np.ones(len(keys))
    scaled = raw / raw.sum() * total
    capped = np.minimum(scaled, MAX_PLAYER_MINUTES)
    for _ in range(8):
        leftover = total - float(capped.sum())
        free = capped < MAX_PLAYER_MINUTES - 1e-9
        if abs(leftover) < 1e-6 or not np.any(free):
            break
        add = leftover * (raw[free] / raw[free].sum())
        capped[free] = np.minimum(capped[free] + add, MAX_PLAYER_MINUTES)
    # Keep one decimal so the UI steps of 2 stay readable after scaling.
    rounded = np.round(capped, 1)
    drift = round(total - float(rounded.sum()), 1)
    if len(rounded):
        rounded[int(np.argmax(rounded))] = round(rounded[int(np.argmax(rounded))] + drift, 1)
    return {key: float(max(0.0, value)) for key, value in zip(keys, rounded, strict=True)}


def _cache_key(
    setup: GameSetup, engine: SimulationEngine, runs: int, lineup_token: str
) -> str:
    payload = {
        "event_id": setup.event_id,
        "players": [
            {
                "key": player.key,
                "minutes": player.minutes,
                "team": player.team,
                "starter": player.starter,
            }
            for player in setup.players
        ],
        "score": None
        if setup.score_target is None
        else {
            "home_margin": setup.score_target.home_margin,
            "total": setup.score_target.total,
        },
        "lineup": lineup_token,
        "engine": engine.name,
        "version": engine.version,
        "runs": runs,
        "game_date": setup.game_date,
        "market_margin": setup.market_margin,
        "market_total": setup.market_total,
        "locked_minutes": dict(setup.locked_minutes),
        "data_date": getattr(engine, "data_date", None),
        "outs": [player.key for player in setup.players if player.out],
        "score_mode": setup.score_mode,
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def _seed_from_key(key: str) -> int:
    return int(key[:8], 16)


def _store(run_id, key, setup, engine, result, summary) -> None:
    team = np.asarray(result.team_score, dtype=np.int16)
    stats = np.asarray(result.player_stats, dtype=np.int16)
    minutes = None
    if result.player_minutes is not None:
        minutes = np.asarray(result.player_minutes, dtype=np.float32)
    stored_result = result.__class__(
        team_score=team,
        player_stats=stats,
        player_keys=result.player_keys,
        stats=result.stats,
        player_minutes=minutes,
        data_date=result.data_date,
        unmatched=result.unmatched,
    )
    _cache[run_id] = {
        "key": key,
        "setup": setup,
        "engine": engine,
        "result": stored_result,
        "summary": summary,
        "created": time.monotonic(),
        "touched": time.monotonic(),
    }
    _by_key[key] = run_id
    _cache.move_to_end(run_id)
    while len(_cache) > MAX_CACHED_RUNS:
        old_id, old = _cache.popitem(last=False)
        if _by_key.get(old["key"]) == old_id:
            _by_key.pop(old["key"], None)


def _evict() -> None:
    now = time.monotonic()
    expired = [
        run_id
        for run_id, stored in _cache.items()
        if now - stored["created"] > RUN_TTL_SECONDS
    ]
    for run_id in expired:
        stored = _cache.pop(run_id)
        if _by_key.get(stored["key"]) == run_id:
            _by_key.pop(stored["key"], None)


def _summarize(run_id, setup: GameSetup, engine, result) -> dict[str, Any]:
    scores = result.team_score.astype(np.int32)
    away = scores[:, 0]
    home = scores[:, 1]
    margin = home - away
    total = away + home
    points = result.stats.index("points")
    box = []
    for index, player in enumerate(setup.players):
        pts = result.player_stats[:, index, points]
        minutes = player.minutes
        if result.player_minutes is not None:
            minutes = float(result.player_minutes[:, index].mean())
        played = (not player.out) and (
            minutes > 0 or np.any(result.player_stats[:, index, :] != 0)
        )
        box.append(
            {
                "key": player.key,
                "name": player.name,
                "team": player.team,
                "minutes": minutes,
                "pts": float(pts.mean()) if played else 0.0,
                "reb": _mean_stat(result, index, "rebounds", minutes if played else 0.0),
                "ast": _mean_stat(result, index, "assists", minutes if played else 0.0),
                "threes": _mean_stat(result, index, "threes", minutes if played else 0.0),
                "pts_p10": float(np.percentile(pts, 10)) if played else 0.0,
                "pts_p90": float(np.percentile(pts, 90)) if played else 0.0,
            }
        )
    return {
        "run_id": run_id,
        "runs": int(scores.shape[0]),
        "as_of": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "engine": {
            "mode": engine.name,
            "is_placeholder": engine.is_placeholder,
            "supports_score_target": engine.supports_score_target,
            "uses_market_lines": bool(getattr(engine, "uses_market_lines", False)),
            "runs": int(result.team_score.shape[0]),
            "data_date": result.data_date or getattr(engine, "data_date", None),
            "data_stale": bool(getattr(engine, "data_stale", False)),
            "custom_runs": bool(SIMULATION_CUSTOM_RUNS),
            "game_bets": bool(SIMULATION_GAME_BETS),
        },
        "data_date": result.data_date or getattr(engine, "data_date", None),
        "data_stale": bool(getattr(engine, "data_stale", False)),
        "unmatched": list(result.unmatched),
        "away_score": float(away.mean()),
        "home_score": float(home.mean()),
        "away_score_p10": float(np.percentile(away, 10)),
        "away_score_p90": float(np.percentile(away, 90)),
        "home_score_p10": float(np.percentile(home, 10)),
        "home_score_p90": float(np.percentile(home, 90)),
        "away_win_pct": float(np.mean(away > home)),
        "home_win_pct": float(np.mean(home > away)),
        "home_margin": float(margin.mean()),
        "total": float(total.mean()),
        "margin_hist": _histogram(margin, width=3),
        "total_hist": _histogram(total, width=4),
        "box_score": box,
        "setup": {
            "event_id": setup.event_id,
            "minutes": {player.key: player.minutes for player in setup.players},
            "score": None
            if setup.score_target is None
            else {
                "home_margin": setup.score_target.home_margin,
                "total": setup.score_target.total,
            },
            "score_mode": setup.score_mode,
            "starters": {
                "away": [player.key for player in setup.players if player.team == "away" and player.starter],
                "home": [player.key for player in setup.players if player.team == "home" and player.starter],
            },
        },
    }


def _mean_stat(result, index, name, minutes) -> float:
    if name not in result.stats:
        return 0.0
    if result.player_minutes is None and minutes <= 0:
        return 0.0
    return float(result.player_stats[:, index, result.stats.index(name)].mean())


def _histogram(values: np.ndarray, *, width: int) -> list[dict[str, float]]:
    if values.size == 0:
        return []
    low = int(np.floor(values.min() / width) * width)
    high = int(np.ceil(values.max() / width) * width) + width
    bins = []
    for start in range(low, high, width):
        count = int(np.count_nonzero((values >= start) & (values < start + width)))
        bins.append({"start": start, "end": start + width, "count": count})
    return bins
