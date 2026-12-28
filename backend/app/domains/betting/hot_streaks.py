"""Hottest last-five stretches in one basketball game, from nightly log rows.

The picker is pure: callers pass the cached rows, the two teams, and the tip
date. Shared row dicts are never modified.
"""

from __future__ import annotations

import math
import statistics
from datetime import date
from typing import Any, Callable, Iterable

from app.core.wnba_abbrevs import canonical_abbrev
from app.domains.betting.basketball_advanced_stats import canonical_nba_abbrev
from app.domains.betting.player_match_keys import match_player_key
from app.domains.betting.season_log_aggregates import played_before
from app.domains.betting.season_log_index import cached_player_index

# Last-five floor and required gap over the season average. Tune here.
HOT_STREAK_STATS: tuple[dict[str, Any], ...] = (
    {"key": "pts", "field": "PTS", "label": "points", "min_last5": 12.0, "min_diff": 3.0},
    {"key": "reb", "field": "REB", "label": "rebounds", "min_last5": 6.0, "min_diff": 1.5},
    {"key": "ast", "field": "AST", "label": "assists", "min_last5": 4.0, "min_diff": 1.5},
    {"key": "fg3m", "field": "FG3M", "label": "threes", "min_last5": 2.0, "min_diff": 1.0},
    {"key": "blk", "field": "BLK", "label": "blocks", "min_last5": 2.0, "min_diff": 0.7},
    {"key": "stl", "field": "STL", "label": "steals", "min_last5": 2.0, "min_diff": 0.7},
)

_MIN_GAMES = 15
_MIN_MINUTES = 20.0
_UNAVAILABLE = {"out", "suspension"}


def pick_hot_streaks(
    player_rows: list[dict[str, Any]],
    team_rows: list[dict[str, Any]],
    *,
    away_abbrev: str,
    home_abbrev: str,
    tip_date: date,
    roster_teams: dict[str, str] | None = None,
    injuries: Iterable[tuple[str, str]] | None = None,
    fetched_at: float | None = None,
    league: str = "nba",
) -> list[dict[str, Any]]:
    """Return up to three hottest player-stat runs, highest score first."""
    canon = canonical_abbrev if league == "wnba" else canonical_nba_abbrev
    indexed = cached_player_index(
        player_rows if isinstance(player_rows, list) else [],
        league=league,
        bucket="player_base",
        fetched_at=fetched_at,
    )
    unavailable = _unavailable_keys(injuries)
    team_games = _recent_team_games(team_rows, tip_date, canon)
    skip_activity = not team_rows
    away = canon(away_abbrev)
    home = canon(home_abbrev)
    roster = roster_teams or {}

    candidates: list[dict[str, Any]] = []
    for key, rows in indexed.items():
        season = _competitive_games(rows, tip_date)
        if len(season) < _MIN_GAMES:
            continue
        last5 = season[:5]
        if _mean(season, "MIN") < _MIN_MINUTES or _mean(last5, "MIN") < _MIN_MINUTES:
            continue
        newest_team = canon(str(season[0].get("TEAM_ABBREVIATION") or ""))
        if not skip_activity and not _played_recently(season, team_games.get(newest_team)):
            continue
        name = str(season[0].get("PLAYER_NAME") or key)
        if match_player_key(name) in unavailable or key in unavailable:
            continue
        roster_team = roster.get(key) or roster.get(match_player_key(name))
        side_team = canon(roster_team or newest_team)
        if side_team == away:
            side = "away"
        elif side_team == home:
            side = "home"
        else:
            continue
        best = _best_stat(season, last5)
        if best is None:
            continue
        best.update(
            {
                "player_key": key,
                "name": name,
                "side": side,
                "log_team": newest_team,
            }
        )
        candidates.append(best)

    candidates.sort(key=lambda row: (-row["score"], row["name"]))
    return candidates[:3]


def _competitive_games(rows: list[dict[str, Any]], tip_date: date) -> list[dict[str, Any]]:
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for row in rows:
        if row.get("SEASON_TYPE") == "Pre Season":
            continue
        game_id = str(row.get("GAME_ID") or "")
        if game_id:
            if game_id in seen:
                continue
            seen.add(game_id)
        unique.append(row)
    return played_before(unique, tip_date)


def _recent_team_games(
    team_rows: list[dict[str, Any]],
    tip_date: date,
    canon: Callable[[str], str],
) -> dict[str, set[str]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    seen: dict[str, set[str]] = {}
    newest_first = sorted(
        [row for row in team_rows if isinstance(row, dict)],
        key=lambda row: str(row.get("GAME_DATE") or ""),
        reverse=True,
    )
    # Team logs can omit MIN, so date/season filters run here instead of played_before.
    for row in newest_first:
        if row.get("SEASON_TYPE") == "Pre Season":
            continue
        played = str(row.get("GAME_DATE") or "")[:10]
        try:
            if date.fromisoformat(played) >= tip_date:
                continue
        except ValueError:
            continue
        team = canon(str(row.get("TEAM_ABBREVIATION") or ""))
        game_id = str(row.get("GAME_ID") or "")
        if not team or not game_id:
            continue
        already = seen.setdefault(team, set())
        if game_id in already:
            continue
        bucket = grouped.setdefault(team, [])
        if len(bucket) >= 3:
            continue
        already.add(game_id)
        bucket.append(row)
    return {team: {str(row.get("GAME_ID")) for row in rows} for team, rows in grouped.items()}


def _played_recently(
    season: list[dict[str, Any]], recent_ids: set[str] | None
) -> bool:
    if not recent_ids:
        return False
    played = {str(row.get("GAME_ID") or "") for row in season}
    return bool(played & recent_ids)


def _best_stat(
    season: list[dict[str, Any]], last5: list[dict[str, Any]]
) -> dict[str, Any] | None:
    best: dict[str, Any] | None = None
    for spec in HOT_STREAK_STATS:
        field = spec["field"]
        season_vals = [_num(row.get(field)) for row in season]
        last_vals = [_num(row.get(field)) for row in last5]
        if any(value is None for value in season_vals + last_vals):
            continue
        season_numbers = [float(value) for value in season_vals]  # type: ignore[arg-type]
        last_numbers = [float(value) for value in last_vals]  # type: ignore[arg-type]
        season_avg = sum(season_numbers) / len(season_numbers)
        last5_avg = sum(last_numbers) / len(last_numbers)
        if last5_avg < spec["min_last5"]:
            continue
        if last5_avg - season_avg < spec["min_diff"]:
            continue
        above = sum(1 for value in last_numbers if value > season_avg)
        if above < 3:
            continue
        if len(season_numbers) < 2:
            continue
        stdev = statistics.stdev(season_numbers)
        if stdev == 0:
            continue
        score = (last5_avg - season_avg) / (stdev / math.sqrt(5))
        candidate = {
            "stat": spec["key"],
            "label": spec["label"],
            "last5_avg": last5_avg,
            "season_avg": season_avg,
            "diff": last5_avg - season_avg,
            "games": list(reversed(last_numbers)),
            "score": score,
        }
        if best is None or candidate["score"] > best["score"]:
            best = candidate
    return best


def _unavailable_keys(injuries: Iterable[tuple[str, str]] | None) -> set[str]:
    keys: set[str] = set()
    for name, status in injuries or []:
        if str(status or "").strip().casefold() not in _UNAVAILABLE:
            continue
        key = match_player_key(str(name or ""))
        if key:
            keys.add(key)
    return keys


def _mean(rows: list[dict[str, Any]], field: str) -> float:
    values = [_num(row.get(field)) for row in rows]
    if not values or any(value is None for value in values):
        return 0.0
    return sum(float(value) for value in values) / len(values)  # type: ignore[arg-type]


def _num(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool) or raw == "":
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if value == value else None
