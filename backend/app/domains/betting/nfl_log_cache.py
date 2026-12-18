"""On-disk NFL tables written by the weekly job.

Pages and jobs read these files and do not call nflverse. A file older than
ten days logs a warning at most once an hour. Ten days is past one weekly
run and still inside the second week, matching the 36-hour mark on the
nightly NBA and WNBA files.
"""

from __future__ import annotations

import logging
import shutil
import time
from pathlib import Path
from typing import Any, TypedDict

from app.domains.betting.season_log_cache import CACHE_DIR, write_json_atomic

logger = logging.getLogger(__name__)

NFL_CACHE_VERSION = 1
NFL_STALE_AFTER_SECONDS = 10 * 24 * 60 * 60
_STALE_WARNING_INTERVAL_SECONDS = 60 * 60
_stale_warned_at: dict[str, float] = {}


class NflLogsStatus(TypedDict):
    fetched_at: float | None
    age_hours: float | None
    season: int | None
    rows: dict[str, int]


def table_dir(*, previous: bool) -> Path:
    return CACHE_DIR / ("nfl_prev" if previous else "nfl")


def manifest_path(*, previous: bool) -> Path:
    name = "nfl_prev.json" if previous else "nfl.json"
    return CACHE_DIR / name


def _read_roots() -> list[Path]:
    """Cwd cache first, then the repo-root cache and the backend cache.

    The API process is started in ``backend/`` and the weekly job is started
    at the repo root, so the same relative path points at two directories.
    A test that points ``CACHE_DIR`` somewhere else stays there.
    """
    roots = [CACHE_DIR]
    if CACHE_DIR != Path("data/cache/season_logs"):
        return roots
    here = Path(__file__).resolve()
    roots.extend(
        (
            here.parents[4] / "data" / "cache" / "season_logs",
            here.parents[3] / "data" / "cache" / "season_logs",
        )
    )
    unique: list[Path] = []
    seen: set[str] = set()
    for root in roots:
        try:
            key = str(root.resolve())
        except OSError:
            key = str(root)
        if key in seen:
            continue
        seen.add(key)
        unique.append(root)
    return unique


def _readable(relative: str) -> Path | None:
    for root in _read_roots():
        path = root / relative
        if path.is_file():
            return path
    return None


def nfl_logs_status() -> NflLogsStatus:
    """Age and row counts for the current-season manifest. Last season is not aged."""
    payload = read_manifest(previous=False)
    fetched_at = None if payload is None else _clock(payload.get("fetched_at"))
    season = None if payload is None else _season(payload.get("season"))
    rows = _counts(payload)
    _warn_if_stale(fetched_at)
    age_hours = None if fetched_at is None else (time.time() - fetched_at) / 3600
    return {
        "fetched_at": fetched_at,
        "age_hours": age_hours,
        "season": season,
        "rows": rows,
    }


def load_nfl_table(name: str, *, previous: bool = False):
    """Read one cached table. This does not call nflverse."""
    import polars as pl

    _warn_if_stale(_clock((read_manifest(previous=False) or {}).get("fetched_at")))
    path = _readable(f"{'nfl_prev' if previous else 'nfl'}/{name}.parquet")
    if path is None:
        path = table_dir(previous=previous) / f"{name}.parquet"
    return pl.read_parquet(path)


def read_manifest(*, previous: bool) -> dict[str, Any] | None:
    name = "nfl_prev.json" if previous else "nfl.json"
    path = _readable(name)
    if path is None:
        return None
    try:
        import json

        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("nfl log cache read failed %s: %s", path, exc)
        return None
    if not isinstance(payload, dict) or payload.get("version") != NFL_CACHE_VERSION:
        return None
    if _clock(payload.get("fetched_at")) is None or _season(payload.get("season")) is None:
        return None
    if not isinstance(payload.get("datasets"), dict):
        return None
    return payload


def write_manifest(*, previous: bool, season: int, datasets: dict[str, int]) -> None:
    write_json_atomic(
        manifest_path(previous=previous),
        {
            "version": NFL_CACHE_VERSION,
            "fetched_at": time.time(),
            "season": season,
            "datasets": datasets,
        },
    )


def swap_table_dir(incoming: Path, *, previous: bool) -> None:
    """Point the cache directory at ``incoming`` and drop the previous tree.

    The rename is the publish. A crash before it leaves the old tables in place.
    """
    dest = table_dir(previous=previous)
    dest.parent.mkdir(parents=True, exist_ok=True)
    backup = dest.with_name(f"{dest.name}.bak")
    if backup.exists():
        shutil.rmtree(backup)
    if dest.exists():
        dest.rename(backup)
    try:
        incoming.rename(dest)
    except Exception:
        if backup.exists() and not dest.exists():
            backup.rename(dest)
        raise
    if backup.exists():
        shutil.rmtree(backup)


def discard_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)


def _counts(payload: dict[str, Any] | None) -> dict[str, int]:
    if payload is None:
        return {}
    raw = payload.get("datasets")
    if not isinstance(raw, dict):
        return {}
    counts: dict[str, int] = {}
    for name, value in raw.items():
        if isinstance(name, str) and isinstance(value, int) and not isinstance(value, bool):
            counts[name] = value
    return counts


def _season(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _clock(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _warn_if_stale(fetched_at: float | None) -> None:
    if fetched_at is None:
        return
    now = time.time()
    age = now - fetched_at
    if age <= NFL_STALE_AFTER_SECONDS:
        return
    last = _stale_warned_at.get("nfl")
    if last is not None and now - last < _STALE_WARNING_INTERVAL_SECONDS:
        return
    _stale_warned_at["nfl"] = now
    logger.warning("nfl logs stale age_hours=%.1f", age / 3600)
