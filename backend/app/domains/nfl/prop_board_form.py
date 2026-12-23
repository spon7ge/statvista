"""L5 / L10 / L15 and H2H from the weekly NFL player cache.

Windows use this season's played games, newest week first. A tie with the line
is not a hit. Head-to-head also includes last season, the same pool the NBA
board uses.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.domains.betting.nfl_log_cache import load_nfl_table
from app.domains.betting.player_match_keys import match_player_key

logger = logging.getLogger(__name__)

_WINDOWS: tuple[int, int, int] = (5, 10, 15)
_ET = ZoneInfo("America/New_York")
_SUFFIX = re.compile(r" (jr\.?|sr\.?|ii|iii|iv|v)$")

_PLAYED_FIELDS = (
    "attempts",
    "carries",
    "targets",
    "def_tackles_solo",
    "def_tackle_assists",
    "def_sacks",
    "fg_att",
    "pat_att",
    "punt_returns",
    "kickoff_returns",
)

_DIRECT: dict[str, tuple[str, ...]] = {
    "passing_yards": ("passing_yards",),
    "passing_touchdowns": ("passing_tds",),
    "passing_completions": ("completions",),
    "passing_attempts": ("attempts",),
    "interceptions": ("passing_interceptions",),
    "passing_rushing_yards": ("passing_yards", "rushing_yards"),
    "passing_rushing_touchdowns": ("passing_tds", "rushing_tds"),
    "rushing_yards": ("rushing_yards",),
    "rushing_attempts": ("carries",),
    "rushing_touchdowns": ("rushing_tds",),
    "receiving_yards": ("receiving_yards",),
    "receiving_touchdowns": ("receiving_tds",),
    "receptions": ("receptions",),
    "rushing_receiving_yards": ("rushing_yards", "receiving_yards"),
    "touchdowns": (
        "passing_tds",
        "rushing_tds",
        "receiving_tds",
        "special_teams_tds",
        "fumble_recovery_tds",
    ),
    "sacks": ("def_sacks",),
    "tackles": ("def_tackles_solo",),
    "tackles_assists": ("def_tackles_solo", "def_tackle_assists"),
    "field_goals_made": ("fg_made",),
    "extra_points_made": ("pat_made",),
    "longest_field_goal": ("fg_long",),
}

_READ_COLUMNS = tuple(
    dict.fromkeys(
        (
            "player_id",
            "player_display_name",
            "headshot_url",
            "season",
            "week",
            "season_type",
            "game_id",
            "team",
            "opponent_team",
            *_PLAYED_FIELDS,
            "passing_yards",
            "passing_tds",
            "completions",
            "passing_interceptions",
            "rushing_yards",
            "rushing_tds",
            "receiving_yards",
            "receiving_tds",
            "receptions",
            "special_teams_tds",
            "fumble_recovery_tds",
            "fg_made",
            "fg_long",
            "pat_made",
        )
    )
)


@dataclass(frozen=True)
class PlayerProfile:
    team: str | None
    opponent: str | None
    home_away: str | None
    headshot_url: str | None
    game_id: str | None = None


@dataclass(frozen=True)
class HitContext:
    current: dict[str, list[dict[str, Any]]]
    h2h: dict[str, list[dict[str, Any]]]
    profiles: dict[str, PlayerProfile]
    unavailable: bool


def hit_rates(
    stat: str,
    side: str,
    line: float,
    games: list[dict[str, Any]],
) -> tuple[int | None, int | None, int | None]:
    newest = _newest(games)
    if not newest:
        return None, None, None
    return tuple(_window_pct(stat, side, line, newest[:window]) for window in _WINDOWS)  # type: ignore[return-value]


def h2h_rate(
    stat: str,
    side: str,
    line: float,
    games: list[dict[str, Any]],
    opponent: str | None,
) -> int | None:
    wanted = _abbrev(opponent)
    if wanted is None:
        return None
    against = [game for game in _newest(games) if _abbrev(game.get("opponent")) == wanted]
    return _window_pct(stat, side, line, against)


def h2h_count(
    stat: str,
    side: str,
    line: float,
    games: list[dict[str, Any]],
    opponent: str | None,
) -> dict[str, int] | None:
    wanted = _abbrev(opponent)
    if wanted is None:
        return None
    against = [game for game in _newest(games) if _abbrev(game.get("opponent")) == wanted]
    return _hit_count(stat, side, line, against)


def season_avg(stat: str, games: list[dict[str, Any]]) -> float | None:
    """Mean of this season's played games for the prop stat."""
    newest = _newest(games)
    if not newest:
        return None
    total = 0.0
    for game in newest:
        actual = _actual(stat, game)
        if actual is None:
            return None
        total += actual
    return round(total / len(newest), 1)


def l10_snapshot(
    stat: str,
    side: str,
    line: float,
    games: list[dict[str, Any]],
) -> dict[str, Any]:
    newest = _newest(games)[:10]
    return {
        "hits": _hit_count(stat, side, line, newest),
        "games": [_game_value(stat, game) for game in newest],
    }


def load_hit_context() -> HitContext:
    """Read the cached week logs. This does not call nflverse."""
    current_frame = _read_table("player_week", previous=False)
    if current_frame is None:
        return HitContext({}, {}, {}, True)
    previous_frame = _read_table("player_week", previous=True)
    schedules = _read_table("schedules", previous=False)
    dates = _gamedays(schedules)
    next_game = _next_games(schedules)
    current = _index(_games_from(current_frame, dates))
    previous = _index(_games_from(previous_frame, dates)) if previous_frame is not None else {}
    h2h = {
        key: [*current.get(key, []), *previous.get(key, [])]
        for key in set(current) | set(previous)
    }
    for games in h2h.values():
        games.sort(key=_order_key, reverse=True)
    return HitContext(
        current=current,
        h2h=h2h,
        profiles=_profiles(current, next_game),
        unavailable=False,
    )


def _newest(games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    played = [game for game in games if game.get("played", True)]
    return sorted(played, key=_order_key, reverse=True)


def _order_key(game: dict[str, Any]) -> tuple[int, int]:
    return int(game.get("season") or 0), int(game.get("week") or 0)


def _window_pct(
    stat: str,
    side: str,
    line: float,
    window: list[dict[str, Any]],
) -> int | None:
    counted = _hit_count(stat, side, line, window)
    if counted is None:
        return None
    return int(round(counted["hits"] / counted["n"] * 100))


def _hit_count(
    stat: str,
    side: str,
    line: float,
    window: list[dict[str, Any]],
) -> dict[str, int] | None:
    if not window:
        return None
    hits = 0
    for game in window:
        actual = _actual(stat, game)
        if actual is None:
            return None
        if side == "over" and actual > line:
            hits += 1
        elif side == "under" and actual < line:
            hits += 1
    return {"hits": hits, "n": len(window)}


def _actual(stat: str, game: dict[str, Any]) -> float | None:
    if stat == "kicking_points":
        stats = game.get("stats") or {}
        return 3 * _num(stats.get("fg_made")) + _num(stats.get("pat_made"))
    fields = _DIRECT.get(stat)
    if fields is None:
        return None
    stats = game.get("stats") or {}
    return sum(_num(stats.get(field)) for field in fields)


def _game_value(stat: str, game: dict[str, Any]) -> dict[str, Any]:
    return {
        "date": str(game.get("date") or ""),
        "opp": game.get("opponent"),
        "home_away": game.get("home_away"),
        "value": _actual(stat, game),
        "low_min": False,
    }


def _num(raw: Any) -> float:
    if raw is None or isinstance(raw, bool):
        return 0.0
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return 0.0
    if value != value:
        return 0.0
    return value


def _abbrev(value: Any) -> str | None:
    text = str(value or "").strip().upper()
    return text or None


def _bare_key(key: str) -> str:
    return _SUFFIX.sub("", key)


def _read_table(name: str, *, previous: bool):
    try:
        frame = load_nfl_table(name, previous=previous)
    except Exception as exc:
        logger.warning("nfl hit-rate table %s previous=%s unavailable: %s", name, int(previous), exc)
        return None
    if getattr(frame, "height", 0) == 0:
        return None
    return frame


def _games_from(frame: Any, dates: dict[str, str]) -> dict[str, tuple[str, list[dict[str, Any]]]]:
    grouped: dict[str, tuple[str, list[dict[str, Any]]]] = {}
    present = [name for name in _READ_COLUMNS if name in frame.columns]
    for row in frame.select(present).iter_rows(named=True):
        season_type = str(row.get("season_type") or "REG").upper()
        if season_type not in {"REG", "POST"}:
            continue
        player_id = str(row.get("player_id") or row.get("player_display_name") or "")
        name = str(row.get("player_display_name") or "").strip()
        if not player_id or not name:
            continue
        game_id = str(row.get("game_id") or "")
        team = str(row.get("team") or "").strip().upper()
        away, home = _sides(game_id)
        game = {
            "season": int(row.get("season") or 0),
            "week": int(row.get("week") or 0),
            "opponent": str(row.get("opponent_team") or "").strip().upper(),
            "date": dates.get(game_id) or "",
            "home_away": "home" if team and team == home else "away" if team and team == away else None,
            "played": _played(row),
            "team": team,
            "headshot_url": str(row.get("headshot_url") or "") or None,
            "stats": {field: row.get(field) for field in _DIRECT_FIELDS_FLAT if field in row},
        }
        name_and_games = grouped.setdefault(player_id, (name, []))
        name_and_games[1].append(game)
    return grouped


_DIRECT_FIELDS_FLAT = tuple(
    dict.fromkeys(field for fields in _DIRECT.values() for field in fields)
)


def _played(row: dict[str, Any]) -> bool:
    return any(_num(row.get(field)) > 0 for field in _PLAYED_FIELDS)


def _sides(game_id: str) -> tuple[str | None, str | None]:
    parts = game_id.split("_")
    if len(parts) < 4:
        return None, None
    return parts[2].upper(), parts[3].upper()


def _index(
    grouped: dict[str, tuple[str, list[dict[str, Any]]]],
) -> dict[str, list[dict[str, Any]]]:
    by_key: dict[str, list[dict[str, Any]]] = {}
    owner: dict[str, str] = {}
    for player_id, (name, games) in grouped.items():
        games.sort(key=_order_key, reverse=True)
        key = match_player_key(name)
        if not key:
            continue
        by_key.setdefault(key, []).extend(games)
        owner.setdefault(key, player_id)
        bare = _bare_key(key)
        if bare and bare != key and bare not in owner:
            by_key[bare] = by_key[key]
            owner[bare] = player_id
    for games in by_key.values():
        games.sort(key=_order_key, reverse=True)
    return by_key


def _profiles(
    current: dict[str, list[dict[str, Any]]],
    next_game: dict[str, tuple[str, str, str | None]],
) -> dict[str, PlayerProfile]:
    profiles: dict[str, PlayerProfile] = {}
    for key, games in current.items():
        played = [game for game in games if game.get("played", True)]
        latest = played[0] if played else (games[0] if games else None)
        if latest is None:
            continue
        team = str(latest.get("team") or "") or None
        opponent, home_away, game_id = next_game.get(team or "", (None, None, None))
        profiles[key] = PlayerProfile(
            team=team,
            opponent=opponent,
            home_away=home_away,
            headshot_url=latest.get("headshot_url"),
            game_id=game_id,
        )
    return profiles


def _gamedays(frame: Any) -> dict[str, str]:
    if frame is None or "game_id" not in frame.columns or "gameday" not in frame.columns:
        return {}
    dates: dict[str, str] = {}
    for row in frame.select(["game_id", "gameday"]).iter_rows(named=True):
        game_id = str(row.get("game_id") or "")
        day = str(row.get("gameday") or "")
        if game_id and day:
            dates[game_id] = day
    return dates


def _next_games(frame: Any) -> dict[str, tuple[str, str, str | None]]:
    """Earliest unplayed game for each team: opponent, home/away, and game id."""
    if frame is None:
        return {}
    needed = {"gameday", "home_team", "away_team", "home_score"}
    if not needed.issubset(set(frame.columns)):
        return {}
    columns = ["gameday", "home_team", "away_team", "home_score"]
    if "game_id" in frame.columns:
        columns.append("game_id")
    if "espn" in frame.columns:
        columns.append("espn")
    upcoming: dict[str, tuple[str, str, str, str | None]] = {}
    for row in frame.select(columns).iter_rows(named=True):
        if row.get("home_score") is not None:
            continue
        day = str(row.get("gameday") or "")
        home = str(row.get("home_team") or "").strip().upper()
        away = str(row.get("away_team") or "").strip().upper()
        if not day or not home or not away or day < _today():
            continue
        game_id = _schedule_game_id(row)
        _keep_earliest(upcoming, home, day, away, "home", game_id)
        _keep_earliest(upcoming, away, day, home, "away", game_id)
    return {
        team: (opponent, side, game_id)
        for team, (_day, opponent, side, game_id) in upcoming.items()
    }


def _today() -> str:
    return datetime.now(_ET).date().isoformat()


def _schedule_game_id(row: dict[str, Any]) -> str | None:
    espn = str(row.get("espn") or "").strip()
    if espn:
        return espn
    game_id = str(row.get("game_id") or "").strip()
    return game_id or None


def _keep_earliest(
    upcoming: dict[str, tuple[str, str, str, str | None]],
    team: str,
    day: str,
    opponent: str,
    side: str,
    game_id: str | None,
) -> None:
    current = upcoming.get(team)
    if current is None or day < current[0]:
        upcoming[team] = (day, opponent, side, game_id)
