"""L5 / L10 / L15 and H2H from the Tennis My Life match archive.

Windows use the current calendar season, newest match first. A tie with the
line is not a hit. A match with no recorded value for that stat is left out
of the window. Head-to-head uses every archived meeting with the upcoming
opponent, including earlier seasons.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import REPO_ROOT
from app.domains.betting.player_match_keys import match_player_key
from app.domains.tennis.match_logs import load_match_games

logger = logging.getLogger(__name__)

_WINDOWS: tuple[int, int, int] = (5, 10, 15)
_CACHE: tuple[str, int, int, "HitContext"] | None = None


@dataclass(frozen=True)
class HitContext:
    current: dict[str, list[dict[str, Any]]]
    h2h: dict[str, list[dict[str, Any]]]
    unavailable: bool


def match_log_dir() -> Path:
    raw = os.environ.get("TENNIS_MATCH_LOG_DIR", "").strip()
    if raw:
        return Path(raw).expanduser()
    return REPO_ROOT / "tml-data"


def hit_rates(
    stat: str,
    side: str,
    line: float,
    games: list[dict[str, Any]],
) -> tuple[int | None, int | None, int | None]:
    usable = _with_stat(stat, games)
    if not usable:
        return None, None, None
    return tuple(_window_pct(stat, side, line, usable[:window]) for window in _WINDOWS)  # type: ignore[return-value]


def h2h_rate(
    stat: str,
    side: str,
    line: float,
    games: list[dict[str, Any]],
    opponent: str | None,
) -> int | None:
    wanted = match_player_key(opponent or "")
    if not wanted:
        return None
    against = [game for game in _with_stat(stat, games) if game.get("opponent_key") == wanted]
    return _window_pct(stat, side, line, against)


def h2h_count(
    stat: str,
    side: str,
    line: float,
    games: list[dict[str, Any]],
    opponent: str | None,
) -> dict[str, int] | None:
    wanted = match_player_key(opponent or "")
    if not wanted:
        return None
    against = [game for game in _with_stat(stat, games) if game.get("opponent_key") == wanted]
    return _hit_count(stat, side, line, against)


def l10_snapshot(
    stat: str,
    side: str,
    line: float,
    games: list[dict[str, Any]],
) -> dict[str, Any]:
    newest = _with_stat(stat, games)[:10]
    return {
        "hits": _hit_count(stat, side, line, newest),
        "games": [_game_value(stat, game) for game in newest],
    }


def load_hit_context(
    *,
    season: int | None = None,
    directory: Path | None = None,
) -> HitContext:
    """Read the on-disk match archive. This does not download it."""
    root = directory or match_log_dir()
    year = datetime.now(timezone.utc).year if season is None else season
    if directory is None:
        cached = _cached(root, year)
        if cached is not None:
            return cached
    context = _build(root, year)
    if directory is None and not context.unavailable:
        _store(root, year, context)
    return context


def _build(root: Path, year: int) -> HitContext:
    if not root.is_dir():
        return HitContext({}, {}, True)
    grouped = _index(load_match_games(root))
    if not grouped:
        return HitContext({}, {}, True)
    current = {
        key: [game for game in games if game.get("season") == year]
        for key, games in grouped.items()
    }
    logger.info("tennis match logs players=%s season=%s", len(grouped), year)
    return HitContext(current=current, h2h=grouped, unavailable=False)


def _index(games: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for game in games:
        key = match_player_key(str(game.get("player") or ""))
        if not key:
            continue
        game["opponent_key"] = match_player_key(str(game.get("opponent") or ""))
        grouped.setdefault(key, []).append(game)
    for rows in grouped.values():
        rows.sort(key=_order_key, reverse=True)
    return grouped


def _order_key(game: dict[str, Any]) -> tuple[int, str, int]:
    return int(game.get("season") or 0), str(game.get("date") or ""), int(game.get("match_num") or 0)


def _with_stat(stat: str, games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [game for game in games if _actual(stat, game) is not None]


def _window_pct(stat: str, side: str, line: float, window: list[dict[str, Any]]) -> int | None:
    counted = _hit_count(stat, side, line, window)
    if counted is None:
        return None
    return int(round(counted["hits"] / counted["n"] * 100))


def _hit_count(stat: str, side: str, line: float, window: list[dict[str, Any]]) -> dict[str, int] | None:
    if not window:
        return None
    hits = 0
    for game in window:
        actual = _actual(stat, game)
        if actual is None:
            return None
        if side == "win" and actual > 0:
            hits += 1
        elif side == "cover" and actual + line > 0:
            hits += 1
        elif side == "over" and actual > line:
            hits += 1
        elif side == "under" and actual < line:
            hits += 1
    return {"hits": hits, "n": len(window)}


def _actual(stat: str, game: dict[str, Any]) -> float | None:
    stats = game.get("stats") or {}
    if stat == "moneyline":
        value = stats.get("won")
    elif stat == "games_spread":
        won = stats.get("games_won")
        opp = stats.get("opponent_games")
        if won is None or opp is None:
            return None
        return float(won) - float(opp)
    elif stat == "total_games":
        value = stats.get("games_played")
    else:
        value = stats.get(stat)
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _game_value(stat: str, game: dict[str, Any]) -> dict[str, Any]:
    return {
        "date": str(game.get("date") or ""),
        "opp": game.get("opponent"),
        "home_away": None,
        "value": _actual(stat, game),
        "low_min": False,
    }


def _cached(root: Path, year: int) -> HitContext | None:
    global _CACHE
    if _CACHE is None or _CACHE[0] != str(root) or _CACHE[1] != year:
        return None
    if _CACHE[2] != _stamp(root):
        return None
    return _CACHE[3]


def _store(root: Path, year: int, context: HitContext) -> None:
    global _CACHE
    _CACHE = (str(root), year, _stamp(root), context)


def _stamp(root: Path) -> int:
    newest = 0.0
    count = 0
    try:
        for path in root.rglob("*.csv"):
            count += 1
            newest = max(newest, path.stat().st_mtime)
    except OSError as exc:
        logger.warning("tennis match log stamp failed: %s", exc)
        return -1
    return count + int(newest)
