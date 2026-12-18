"""Season-wide NBA/WNBA game logs stored by the nightly job.

Pages read these files and do not call stats.nba.com. L5/L10/L15 use the
current season's ``player_base``. H2H uses regular-season games from
``player_base`` and ``player_base_prev``. Preseason rows fill L5/L10/L15 only
when that player has no regular-season or playoff games yet, and they are
left out of H2H.
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import Any, TypedDict

from app.domains.betting.player_match_keys import match_player_key
from app.domains.betting.season_log_fetch import DATASETS as _DATASETS
from app.domains.betting.season_log_index import cached_player_index
from app.domains.nba.prop_board_logs import current_nba_season
from app.domains.wnba.leaders import current_wnba_season_year

logger = logging.getLogger(__name__)

CACHE_DIR = Path("data/cache/season_logs")
CACHE_VERSION = 2
# A missed night should be visible before two full days have passed.
STALE_AFTER_SECONDS = 36 * 60 * 60
STALE_WARNING_INTERVAL_SECONDS = 60 * 60
_LEAGUES = ("nba", "wnba")
_LOG_KEYS = tuple(key for _kind, _measure, key in _DATASETS) + ("player_base_prev",)

# (current mtime, prev mtime) so a nightly replace is picked up without a TTL.
_memory: dict[
    str,
    tuple[tuple[int, int], dict[str, list[dict[str, Any]]], float | None],
] = {}
_stale_warned_at: dict[str, float] = {}


class SeasonLogsStatus(TypedDict):
    fetched_at: float | None
    age_hours: float | None
    rows: dict[str, int]


def season_label(league: str) -> str:
    if league == "nba":
        return current_nba_season()
    if league == "wnba":
        return str(current_wnba_season_year())
    raise ValueError(league)


def previous_season_label(league: str) -> str:
    current = season_label(league)
    if league == "nba":
        start = int(current.split("-", 1)[0]) - 1
        return f"{start}-{str(start + 1)[-2:]}"
    if league == "wnba":
        return str(int(current) - 1)
    raise ValueError(league)


def player_base_splits(
    logs: dict[str, list[dict[str, Any]]], player_name: str
) -> list[dict[str, Any]]:
    key = match_player_key(player_name)
    if not key:
        return []
    matched = _indexed(logs, "player_base").get(key) or []
    competitive = [row for row in matched if row.get("SEASON_TYPE") != "Pre Season"]
    return competitive or list(matched)


def h2h_splits(
    logs: dict[str, list[dict[str, Any]]], player_name: str
) -> list[dict[str, Any]]:
    """Regular-season games from this season and the one before."""
    key = match_player_key(player_name)
    if not key:
        return []
    rows: list[dict[str, Any]] = []
    for bucket in ("player_base", "player_base_prev"):
        for row in _indexed(logs, bucket).get(key) or []:
            if row.get("SEASON_TYPE") != "Regular Season":
                continue
            rows.append(row)
    return rows


def _indexed(
    logs: dict[str, list[dict[str, Any]]], bucket: str
) -> dict[str, list[dict[str, Any]]]:
    rows = logs.get(bucket)
    if not isinstance(rows, list):
        rows = []
    # The logs dict does not carry fetched_at. The list identity is the stamp
    # until a caller that has the file timestamp indexes the bucket itself.
    return cached_player_index(rows, league="", bucket=bucket)


async def load_season_logs(league: str) -> dict[str, list[dict[str, Any]]]:
    """Return the nightly files. This does not call stats.nba.com."""
    return _logs(league)


def read_cached_logs(league: str) -> dict[str, list[dict[str, Any]]]:
    """Return the on-disk season logs without calling stats.nba.com.

    Game preview and the prop board both read this cache. A missing file is
    empty. ``player_base_prev`` comes from ``{league}_prev.json`` when that
    file has rows, and otherwise from the copy stored in ``{league}.json``.
    """
    return _logs(league)


def season_logs_status(league: str) -> SeasonLogsStatus:
    """Age and row counts for the current-season file. Last season is not aged."""
    logs = _logs(league)
    fetched_at = _memory[_memory_key(league)][2]
    age_hours = None if fetched_at is None else (time.time() - fetched_at) / 3600
    return {
        "fetched_at": fetched_at,
        "age_hours": age_hours,
        "rows": {key: len(logs[key]) for key in _LOG_KEYS},
    }


def _logs(league: str) -> dict[str, list[dict[str, Any]]]:
    _require_league(league)
    current_path = _path(league)
    prev_path = _prev_path(league)
    mtimes = (_mtime_ns(current_path), _mtime_ns(prev_path))
    key = _memory_key(league)
    remembered = _memory.get(key)
    if remembered is not None and remembered[0] == mtimes:
        logs, fetched_at = remembered[1], remembered[2]
    else:
        logs, fetched_at = _read_merged(current_path, prev_path)
        _memory[key] = (mtimes, logs, fetched_at)
    _warn_if_stale(key, league, fetched_at)
    return logs


def _require_league(league: str) -> None:
    if league not in _LEAGUES:
        raise ValueError(f"league must be nba or wnba, got: {league}")


def _read_merged(
    current_path: Path, prev_path: Path
) -> tuple[dict[str, list[dict[str, Any]]], float | None]:
    current = _read_payload(current_path)
    logs = _empty()
    fetched_at = None
    if current is not None:
        fetched_at = _clock(current.get("fetched_at"))
        _copy_lists(logs, current.get("logs"))
    # An empty or missing prev file must not wipe rows the current file
    # already carries. The dedicated file wins only when it has rows.
    prev = _read_payload(prev_path)
    if prev is not None:
        raw = prev.get("logs")
        prev_rows = raw.get("player_base_prev") if isinstance(raw, dict) else None
        if isinstance(prev_rows, list) and prev_rows:
            logs["player_base_prev"] = prev_rows
    return logs, fetched_at


def _copy_lists(logs: dict[str, list[dict[str, Any]]], raw: Any) -> None:
    if not isinstance(raw, dict):
        return
    for key in _LOG_KEYS:
        rows = raw.get(key)
        if isinstance(rows, list):
            logs[key] = rows


def _empty() -> dict[str, list[dict[str, Any]]]:
    return {key: [] for key in _LOG_KEYS}


def _warn_if_stale(key: str, league: str, fetched_at: float | None) -> None:
    if fetched_at is None:
        return
    now = time.time()
    age = now - fetched_at
    if age <= STALE_AFTER_SECONDS:
        return
    last = _stale_warned_at.get(key)
    if last is not None and now - last < STALE_WARNING_INTERVAL_SECONDS:
        return
    _stale_warned_at[key] = now
    logger.warning("season logs stale league=%s age_hours=%.1f", league, age / 3600)


def _memory_key(league: str) -> str:
    return f"{CACHE_DIR}:{league}"


def _path(league: str) -> Path:
    return CACHE_DIR / f"{league}.json"


def _prev_path(league: str) -> Path:
    return CACHE_DIR / f"{league}_prev.json"


def _mtime_ns(path: Path) -> int:
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return -1


def _read_payload(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("season log cache read failed %s: %s", path, exc)
        return None
    if not isinstance(payload, dict) or payload.get("version") != CACHE_VERSION:
        return None
    if not isinstance(payload.get("logs"), dict) or _clock(payload.get("fetched_at")) is None:
        return None
    return payload


def _clock(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Replace ``path`` by renaming a finished temp file.

    A reader that opens the destination never sees a half-written document.
    The temp name includes the process id because the host command and the
    stats container can write the same file at once. Each process unlinks
    only its own temp, including when the replace fails.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(json.dumps(payload))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
