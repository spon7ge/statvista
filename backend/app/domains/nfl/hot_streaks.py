"""Hottest last-three stretches in one NFL game, from weekly log rows.

Offense and defense share one top-three list. Shared row dicts are never modified.
"""

from __future__ import annotations

import math
import statistics
from datetime import date
from typing import Any, Iterable

from app.core.scraper_team_odds import nfl_abbrev
from app.domains.betting.player_match_keys import match_player_key
from app.domains.nfl.player_stats import played

# Last-three floor and required gap over the season average. Tune here.
HOT_STREAK_STATS: tuple[dict[str, Any], ...] = (
    {"key": "pass_yds", "label": "passing yards", "min_last3": 220.0, "min_diff": 30.0},
    {"key": "rush_yds", "label": "rushing yards", "min_last3": 60.0, "min_diff": 20.0},
    {"key": "rec_yds", "label": "receiving yards", "min_last3": 50.0, "min_diff": 20.0},
    {"key": "tackles", "label": "tackles", "min_last3": 7.0, "min_diff": 2.0},
    {"key": "sacks", "label": "sacks", "min_last3": 1.0, "min_diff": 0.4},
    {"key": "ints", "label": "interceptions", "min_last3": 0.7, "min_diff": 0.3},
)

_MIN_GAMES = 6
_WINDOW = 3
_ABOVE = 2
_UNAVAILABLE = {"out", "injured reserve", "suspension", "suspended"}
_COMPETITIVE = {"REG", "POST"}


def pick_hot_streaks(
    player_rows: list[dict[str, Any]],
    schedules: list[dict[str, Any]],
    *,
    away_abbrev: str,
    home_abbrev: str,
    tip_date: date,
    roster_teams: dict[str, str] | None = None,
    injuries: Iterable[tuple[str, str]] | None = None,
) -> list[dict[str, Any]]:
    """Return up to three hottest player-stat runs, highest score first."""
    dates = _game_dates(schedules)
    grouped = _group_players(player_rows, dates, tip_date)
    team_games = _recent_team_games(schedules, tip_date)
    skip_activity = not schedules
    unavailable = _unavailable_keys(injuries)
    away = _canon(away_abbrev)
    home = _canon(home_abbrev)
    roster = roster_teams or {}

    candidates: list[dict[str, Any]] = []
    for key, rows in grouped.items():
        if len(rows) < _MIN_GAMES:
            continue
        last3 = rows[:_WINDOW]
        newest_team = _canon(str(rows[0].get("team") or ""))
        if not skip_activity and not _played_recently(rows, team_games.get(newest_team)):
            continue
        name = str(rows[0].get("player_display_name") or key)
        if match_player_key(name) in unavailable or key in unavailable:
            continue
        roster_team = roster.get(key) or roster.get(match_player_key(name))
        side_team = _canon(roster_team or newest_team)
        if side_team == away:
            side = "away"
        elif side_team == home:
            side = "home"
        else:
            continue
        best = _best_stat(rows, last3)
        if best is None:
            continue
        best.update({"player_key": key, "name": name, "side": side, "log_team": newest_team})
        candidates.append(best)

    candidates.sort(key=lambda row: (-row["score"], row["name"]))
    return candidates[:3]


def _canon(abbrev: str) -> str:
    mapped = nfl_abbrev(abbrev)
    return mapped or str(abbrev or "").strip().upper()


def _game_dates(schedules: list[dict[str, Any]]) -> dict[str, str]:
    dates: dict[str, str] = {}
    for row in schedules:
        if not isinstance(row, dict):
            continue
        game_id = str(row.get("game_id") or "").strip()
        day = str(row.get("gameday") or row.get("date") or "")[:10]
        if game_id and day:
            dates[game_id] = day
    return dates


def _group_players(
    player_rows: list[dict[str, Any]],
    dates: dict[str, str],
    tip_date: date,
) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    seen: dict[str, set[str]] = {}
    for row in player_rows:
        if not isinstance(row, dict):
            continue
        if str(row.get("season_type") or "REG").upper() not in _COMPETITIVE:
            continue
        if not played(row):
            continue
        game_id = str(row.get("game_id") or "").strip()
        day = dates.get(game_id)
        if day:
            try:
                if date.fromisoformat(day) >= tip_date:
                    continue
            except ValueError:
                continue
        key = match_player_key(str(row.get("player_display_name") or ""))
        if not key:
            continue
        already = seen.setdefault(key, set())
        if game_id:
            if game_id in already:
                continue
            already.add(game_id)
        grouped.setdefault(key, []).append(row)
    for rows in grouped.values():
        rows.sort(key=lambda row: _sort_key(row, dates), reverse=True)
    return grouped


def _sort_key(row: dict[str, Any], dates: dict[str, str]) -> tuple[str, int]:
    game_id = str(row.get("game_id") or "")
    day = dates.get(game_id) or ""
    try:
        week = int(row.get("week") or 0)
    except (TypeError, ValueError):
        week = 0
    return day, week


def _recent_team_games(
    schedules: list[dict[str, Any]], tip_date: date
) -> dict[str, set[str]]:
    grouped: dict[str, list[tuple[str, str]]] = {}
    for row in schedules:
        if not isinstance(row, dict):
            continue
        if str(row.get("game_type") or "REG").upper() not in _COMPETITIVE:
            continue
        day = str(row.get("gameday") or "")[:10]
        try:
            if date.fromisoformat(day) >= tip_date:
                continue
        except ValueError:
            continue
        game_id = str(row.get("game_id") or "").strip()
        if not game_id:
            continue
        for side in ("away_team", "home_team"):
            team = _canon(str(row.get(side) or ""))
            if team:
                grouped.setdefault(team, []).append((day, game_id))
    recent: dict[str, set[str]] = {}
    for team, games in grouped.items():
        newest = sorted(set(games), reverse=True)[:_WINDOW]
        recent[team] = {game_id for _, game_id in newest}
    return recent


def _played_recently(rows: list[dict[str, Any]], recent_ids: set[str] | None) -> bool:
    if not recent_ids:
        return False
    played_ids = {str(row.get("game_id") or "") for row in rows}
    return bool(played_ids & recent_ids)


def _stat_value(row: dict[str, Any], key: str) -> float | None:
    if key == "tackles":
        solo = _num(row.get("def_tackles_solo"))
        assists = _num(row.get("def_tackle_assists"))
        if solo is None or assists is None:
            return None
        return solo + assists
    field = {
        "pass_yds": "passing_yards",
        "rush_yds": "rushing_yards",
        "rec_yds": "receiving_yards",
        "sacks": "def_sacks",
        "ints": "def_interceptions",
    }.get(key)
    if field is None:
        return None
    return _num(row.get(field))


def _best_stat(
    season: list[dict[str, Any]], last3: list[dict[str, Any]]
) -> dict[str, Any] | None:
    best: dict[str, Any] | None = None
    for spec in HOT_STREAK_STATS:
        season_vals = [_stat_value(row, spec["key"]) for row in season]
        last_vals = [_stat_value(row, spec["key"]) for row in last3]
        if any(value is None for value in season_vals + last_vals):
            continue
        season_numbers = [float(value) for value in season_vals]  # type: ignore[arg-type]
        last_numbers = [float(value) for value in last_vals]  # type: ignore[arg-type]
        season_avg = sum(season_numbers) / len(season_numbers)
        last3_avg = sum(last_numbers) / len(last_numbers)
        if last3_avg < spec["min_last3"]:
            continue
        if last3_avg - season_avg < spec["min_diff"]:
            continue
        above = sum(1 for value in last_numbers if value > season_avg)
        if above < _ABOVE:
            continue
        if len(season_numbers) < 2:
            continue
        stdev = statistics.stdev(season_numbers)
        if stdev == 0:
            continue
        score = (last3_avg - season_avg) / (stdev / math.sqrt(_WINDOW))
        candidate = {
            "stat": spec["key"],
            "label": spec["label"],
            "last3_avg": last3_avg,
            "season_avg": season_avg,
            "diff": last3_avg - season_avg,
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


def _num(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool) or raw == "":
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if value == value else None
