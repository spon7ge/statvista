"""Official NBA advanced season stats collected by the nightly job.

Player pages read the cache and do not call stats.nba.com.
"""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from app.domains.betting import season_log_cache as cache
from app.domains.betting.basketball_advanced_stats import (
    _weighted_mean,
    canonical_nba_abbrev,
)
from app.domains.betting.player_match_keys import match_player_key
from app.domains.betting.season_log_index import cached_player_index
from app.domains.nba.player_slug import player_slug
from app.domains.nba.schemas_player_profile import (
    PlayerProfileAdvancedStats,
    PlayerProfileSeasonLine,
)

logger = logging.getLogger(__name__)

CACHE_FILENAME = "nba_advanced_seasons.json"

# (response field, NBA field, scale, decimal places)
FIELDS = (
    ("gp", "GP", 1, 0),
    ("min", "MIN", 1, 1),
    ("off_rtg", "OFF_RATING", 1, 1),
    ("def_rtg", "DEF_RATING", 1, 1),
    ("net_rtg", "NET_RATING", 1, 1),
    ("ast_pct", "AST_PCT", 100, 1),
    ("ast_to", "AST_TO", 1, 2),
    ("ast_ratio", "AST_RATIO", 1, 1),
    ("oreb_pct", "OREB_PCT", 100, 1),
    ("dreb_pct", "DREB_PCT", 100, 1),
    ("reb_pct", "REB_PCT", 100, 1),
    # NBA reports player turnover ratio directly in percentage points.
    ("to_ratio", "TM_TOV_PCT", 1, 1),
    ("efg_pct", "EFG_PCT", 100, 1),
    ("ts_pct", "TS_PCT", 100, 1),
    ("usg_pct", "USG_PCT", 100, 1),
    ("pace", "PACE", 1, 2),
    ("pie", "PIE", 100, 1),
)


class AdvancedSeasonsCache(BaseModel):
    seasons: dict[str, list[dict[str, Any]]]


def cache_path() -> Path:
    return cache.CACHE_DIR / CACHE_FILENAME


def read_advanced_cache() -> dict[str, list[dict[str, Any]]]:
    """Read the cache. Raise when an existing file cannot be read."""
    try:
        text = cache_path().read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    return AdvancedSeasonsCache.model_validate_json(text).seasons


_Entries = dict[str, list[tuple[str, dict[str, Any]]]]


class _Index:
    def __init__(self, seasons: dict[str, list[dict[str, Any]]]) -> None:
        self.by_name: _Entries = {}
        self.by_id: _Entries = {}
        for season, rows in seasons.items():
            for row in rows:
                name = player_slug(str(row.get("PLAYER_NAME") or ""))
                if name:
                    self.by_name.setdefault(name, []).append((season, row))
                if row.get("PLAYER_ID") is not None:
                    self.by_id.setdefault(str(row["PLAYER_ID"]), []).append((season, row))


_memory: tuple[tuple[str, int], _Index] | None = None


def _index() -> _Index:
    """Index official rows by name and NBA player id until the file changes."""
    global _memory
    path = cache_path()
    try:
        stamp = (str(path), path.stat().st_mtime_ns)
    except FileNotFoundError:
        _memory = None
        return _Index({})
    except OSError as exc:
        logger.warning("NBA advanced season cache unreadable: %s", exc)
        return _Index({})
    if _memory is not None and _memory[0] == stamp:
        return _memory[1]
    try:
        seasons = read_advanced_cache()
    except (OSError, ValidationError) as exc:
        logger.warning("NBA advanced season cache unreadable: %s", exc)
        return _Index({})
    index = _Index(seasons)
    _memory = (stamp, index)
    return index


def number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _convert(row: dict[str, Any]) -> PlayerProfileAdvancedStats:
    values: dict[str, Any] = {}
    for field, source, scale, digits in FIELDS:
        value = number(row.get(source))
        if value is None:
            values[field] = None
        elif field == "gp":
            values[field] = int(value)
        else:
            values[field] = round(value * scale, digits)
    return PlayerProfileAdvancedStats(**values)


def _player_logs(
    logs: dict[str, list[dict[str, Any]]], bucket: str, key: str
) -> list[dict[str, Any]]:
    rows = logs.get(bucket) or []
    index = cached_player_index(rows, league="nba", bucket=bucket)
    return index.get(match_player_key(key)) or []


def _official_rows(
    key: str, name: str, logs: dict[str, list[dict[str, Any]]]
) -> dict[str, dict[str, Any]]:
    index = _index()
    base = _player_logs(logs, "player_base", key) + _player_logs(
        logs, "player_base_prev", key
    )
    ids = {str(row["PLAYER_ID"]) for row in base if row.get("PLAYER_ID") is not None}
    if len(ids) == 1:
        return dict(index.by_id.get(next(iter(ids)), []))

    candidates: list[tuple[str, dict[str, Any]]] = []
    for candidate in {player_slug(key), player_slug(name)}:
        candidates.extend(index.by_name.get(candidate, []))
    candidate_ids = {str(row.get("PLAYER_ID")) for _season, row in candidates}
    if len(candidate_ids) > 1:
        logger.warning("Ambiguous NBA advanced stats player=%s", key)
        return {}
    if len(candidate_ids) == 1:
        player_id = next(iter(candidate_ids))
        return dict(index.by_id.get(player_id, candidates))
    return {}


def attach_advanced(
    seasons: list[PlayerProfileSeasonLine],
    *,
    key: str,
    name: str,
    logs: dict[str, list[dict[str, Any]]],
) -> list[PlayerProfileSeasonLine]:
    if not seasons:
        return seasons
    official = _official_rows(key, name, logs)
    advanced_logs = [
        row
        for row in _player_logs(logs, "player_adv", key)
        if row.get("SEASON_TYPE") == "Regular Season"
    ]
    base_logs = [
        row
        for row in _player_logs(logs, "player_base", key)
        if row.get("SEASON_TYPE") == "Regular Season"
    ]
    counts: dict[str, int] = {}
    for line in seasons:
        counts[line.label] = counts.get(line.label, 0) + 1

    result: list[PlayerProfileSeasonLine] = []
    for line in seasons:
        split = counts[line.label] > 1
        row = official.get(line.label)
        advanced = line.advanced
        if row is not None and not split:
            advanced = _convert(row)
        else:
            games = [r for r in advanced_logs if r.get("SEASON_YEAR") == line.label]
            base = [r for r in base_logs if r.get("SEASON_YEAR") == line.label]
            if split:
                team = canonical_nba_abbrev(line.team_abbrev or "")
                games = [
                    r for r in games
                    if canonical_nba_abbrev(str(r.get("TEAM_ABBREVIATION") or "")) == team
                ]
                base = [
                    r for r in base
                    if canonical_nba_abbrev(str(r.get("TEAM_ABBREVIATION") or "")) == team
                ]
            if games:
                advanced = _from_games(games, base, advanced)
        result.append(line.model_copy(update={"advanced": advanced}))
    return result


def _ratio(numerator: float | None, denominator: float | None, scale: float = 1) -> float | None:
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return numerator / denominator * scale


def _sum(rows: list[dict[str, Any]], field: str) -> float | None:
    if not rows:
        return None
    values = [number(row.get(field)) for row in rows]
    if any(value is None for value in values):
        return None
    return sum(value for value in values if value is not None)


def _from_games(
    games: list[dict[str, Any]],
    base: list[dict[str, Any]],
    fallback: PlayerProfileAdvancedStats | None,
) -> PlayerProfileAdvancedStats:
    aggregate: dict[str, Any] = {"GP": len(games)}
    minutes = _sum(games, "MIN")
    aggregate["MIN"] = _ratio(minutes, len(games))
    for _field, source, _scale, _digits in FIELDS:
        if source not in ("GP", "MIN"):
            aggregate[source] = _weighted_mean(games, source)

    # Use season totals for shooting and assist ratios, which cannot be
    # recovered exactly by averaging individual games.
    fgm, fga = _sum(base, "FGM"), _sum(base, "FGA")
    fg3m = _sum(base, "FG3M")
    fta, points = _sum(base, "FTA"), _sum(base, "PTS")
    assists, turnovers = _sum(base, "AST"), _sum(base, "TOV")
    exact = {
        "AST_TO": _ratio(assists, turnovers),
        "EFG_PCT": _ratio(
            fgm + 0.5 * fg3m if fgm is not None and fg3m is not None else None,
            fga,
        ),
        "TS_PCT": _ratio(
            points,
            2 * (fga + 0.44 * fta) if fga is not None and fta is not None else None,
        ),
    }
    for source, value in exact.items():
        if value is not None:
            aggregate[source] = value
    converted = _convert(aggregate)
    if fallback is not None:
        missing = {
            field: value
            for field, value in fallback.model_dump().items()
            if value is not None and getattr(converted, field) is None
        }
        converted = converted.model_copy(update=missing)
    return converted
