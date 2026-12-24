"""Roster, ranks, and log windows for one NBA game.

ESPN supplies the roster. Season averages and advanced numbers come from the
ranks file. L5, L10, last game, form, and points allowed come from the nightly
logs. A missing log file is an empty window, not an error.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any, Literal

from app.domains.betting.basketball_advanced_stats import canonical_nba_abbrev
from app.domains.betting.player_match_keys import match_player_key
from app.domains.betting.season_log_aggregates import (
    allowed_table,
    average_line,
    opponent_of,
    played_before,
    side_of,
    team_form,
    window,
)
from app.domains.betting.season_log_cache import read_cached_logs, season_logs_status
from app.domains.betting.season_log_index import cached_player_index
from app.domains.betting.season_ranks import (
    load_player_ranks,
    player_entry,
    preview_leader_rows,
)
from app.domains.nba.game_detail import get_game_detail, is_valid_espn_event_id
from app.domains.nba.schemas_game_detail import GameDetailInjury, NbaGameDetail
from app.domains.nba.schemas_game_players import (
    GamePlayerRow,
    GamePlayersResponse,
    GamePlayersTeam,
    GameTeamPlayers,
    LastGame,
    PlayerAdvanced,
    StatLine,
    StatsAsOf,
    TeamAllowed,
    TeamForm,
)
from app.domains.nba.schemas_team_preview import NbaTeamLeaderCard
from app.providers.espn.nba_roster import fetch_espn_roster, headshot_url_for
from app.providers.espn.nba_team_player_stats import parse_roster_athletes

logger = logging.getLogger(__name__)

_ADVANCED = (
    "usg_pct",
    "efg_pct",
    "ts_pct",
    "ast_pct",
    "ast_to",
    "oreb_pct",
    "dreb_pct",
    "reb_pct",
    "tov_pct",
    "off_rtg",
    "def_rtg",
    "net_rtg",
    "pie",
)
_STALE_HOURS = 36


async def get_nba_game_players(espn_event_id: str) -> GamePlayersResponse:
    if not is_valid_espn_event_id(espn_event_id):
        raise LookupError("Game not found")
    detail = await get_game_detail(espn_event_id)
    logs = read_cached_logs("nba")
    status = season_logs_status("nba")
    try:
        ranks = load_player_ranks("nba")
    except Exception as exc:
        logger.warning("NBA season ranks unavailable: %s", exc)
        ranks = {}
    as_of = _as_of(detail)
    indexed = cached_player_index(
        logs.get("player_base") or [],
        league="nba",
        bucket="player_base",
        fetched_at=status["fetched_at"],
    )
    team_rows = list(logs.get("team_base") or [])
    allowed = allowed_table(team_rows, before=as_of)
    warnings: list[str] = []
    if status["fetched_at"] is None:
        warnings.append("season_logs_missing")
    unmatched = 0
    away, away_misses = await _side(detail, "away", ranks, indexed, team_rows, allowed, as_of)
    home, home_misses = await _side(detail, "home", ranks, indexed, team_rows, allowed, as_of)
    unmatched = away_misses + home_misses
    if unmatched:
        warnings.append(f"unmatched_players:{unmatched}")
    return GamePlayersResponse(
        espn_event_id=espn_event_id,
        as_of_date=as_of.isoformat(),
        stats_as_of=_stats_as_of(status, logs.get("player_base") or []),
        away=away,
        home=home,
        warnings=warnings,
    )


async def _side(
    detail: NbaGameDetail,
    side: Literal["away", "home"],
    ranks: dict[str, Any],
    indexed: dict[str, list[dict[str, Any]]],
    team_rows: list[dict[str, Any]],
    allowed: dict[str, dict[str, Any]],
    as_of: date,
) -> tuple[GameTeamPlayers, int]:
    team = detail.away if side == "away" else detail.home
    injuries = _injuries(detail, side)
    athletes = []
    try:
        payload = await fetch_espn_roster(team.id)
        athletes = parse_roster_athletes(payload if isinstance(payload, dict) else {})
    except Exception as exc:
        logger.warning("NBA roster failed for %s: %s", team.id, exc)
    misses = 0
    players: list[GamePlayerRow] = []
    for athlete in athletes:
        entry = player_entry(ranks, athlete.name)
        key = match_player_key(athlete.name)
        rows = _competitive(indexed.get(key) or [])
        if not entry and not rows:
            misses += 1
        players.append(
            GamePlayerRow(
                player_key=key,
                espn_athlete_id=athlete.player_id,
                name=athlete.name,
                jersey=athlete.jersey,
                position=athlete.position,
                headshot_url=athlete.headshot_url,
                injury_status=injuries.get(key),
                season=_season_with_threes(entry, rows, before=as_of),
                l5=_line(window(rows, before=as_of, limit=5)),
                l10=_line(window(rows, before=as_of, limit=10)),
                advanced=_advanced(entry),
                last_game=_last_game(window(rows, before=as_of, limit=1)),
            )
        )
    form = team_form(team_rows, team.abbrev, before=as_of)
    by_name = {athlete.name: athlete for athlete in athletes}
    leaders: list[NbaTeamLeaderCard] = []
    for row in preview_leader_rows(ranks, [athlete.name for athlete in athletes]):
        athlete = by_name.get(str(row["name"]))
        if athlete is None:
            continue
        leaders.append(
            NbaTeamLeaderCard(
                key=row["key"],
                label=str(row["label"]),
                rank=row["rank"],
                value=str(row["value"]),
                player_id=athlete.player_id,
                last_name=athlete.last_name,
                name=athlete.name,
                headshot_url=headshot_url_for(athlete.player_id),
            )
        )
    return (
        GameTeamPlayers(
            side=side,
            team=GamePlayersTeam(
                id=team.id,
                abbrev=team.abbrev,
                name=team.name,
                logo_url=team.logo_url,
                form=TeamForm(**form),
                allowed=_allowed(allowed.get(canonical_nba_abbrev(team.abbrev)) or {}),
            ),
            leaders=leaders,
            players=players,
        ),
        misses,
    )


def _competitive(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    played = [row for row in rows if row.get("SEASON_TYPE") != "Pre Season"]
    return played or rows


def _line(rows: list[dict[str, Any]]) -> StatLine | None:
    averaged = average_line(rows)
    return StatLine(**averaged) if averaged else None


def _season_line(entry: dict[str, Any]) -> StatLine | None:
    if not entry:
        return None
    values = {
        "gp": entry.get("gp") if isinstance(entry.get("gp"), int) else None,
        "min": _float(entry.get("min")),
        "pts": _float(entry.get("pts")),
        "reb": _float(entry.get("reb")),
        "ast": _float(entry.get("ast")),
        "stl": _float(entry.get("stl")),
        "blk": _float(entry.get("blk")),
        "tov": _float(entry.get("to")),
        "fg_pct": _float(entry.get("fg_pct")),
        "fg3_pct": _float(entry.get("fg3_pct")),
        "ft_pct": _float(entry.get("ft_pct")),
    }
    if all(value is None for value in values.values()):
        return None
    return StatLine(**values)


def _season_with_threes(
    entry: dict[str, Any],
    rows: list[dict[str, Any]],
    *,
    before: date,
) -> StatLine | None:
    """Ranks store 3P% but not makes per game. Those come from the base logs."""
    line = _season_line(entry)
    if line is None:
        return None
    averaged = average_line(played_before(rows, before))
    fg3m = None if averaged is None else averaged.get("fg3m")
    return line.model_copy(update={"fg3m": fg3m})


def _advanced(entry: dict[str, Any]) -> PlayerAdvanced | None:
    if not entry:
        return None
    fields = {
        key: value
        for key in _ADVANCED
        if isinstance((value := entry.get(key)), str) and value
    }
    return PlayerAdvanced(**fields) if fields else None


def _last_game(rows: list[dict[str, Any]]) -> LastGame | None:
    if not rows:
        return None
    row = rows[0]
    played = str(row.get("GAME_DATE") or "")[:10]
    pts = _float(row.get("PTS"))
    reb = _float(row.get("REB"))
    ast = _float(row.get("AST"))
    side = side_of(row)
    return LastGame(
        date=played,
        opp=opponent_of(row),
        home_away=side if side in ("home", "away") else None,
        min=_float(row.get("MIN")),
        pts=pts,
        reb=reb,
        ast=ast,
        fg3m=_float(row.get("FG3M")),
        pra=None if None in (pts, reb, ast) else round(pts + reb + ast, 1),
    )


def _injuries(detail: NbaGameDetail, side: str) -> dict[str, str]:
    block = detail.injuries
    if block is None:
        return {}
    rows: list[GameDetailInjury] = block.away if side == "away" else block.home
    return {
        match_player_key(injury.name): injury.status
        for injury in rows
        if match_player_key(injury.name)
    }


def _as_of(detail: NbaGameDetail) -> date:
    if detail.game_date:
        try:
            return date.fromisoformat(detail.game_date)
        except ValueError:
            pass
    return datetime.now(timezone.utc).date()


def _stats_as_of(status: dict[str, Any], rows: list[dict[str, Any]]) -> StatsAsOf:
    fetched = status.get("fetched_at")
    age = status.get("age_hours")
    through = ""
    for row in rows:
        text = str(row.get("GAME_DATE") or "")[:10]
        if text > through:
            through = text
    fetched_at = None
    if isinstance(fetched, (int, float)) and not isinstance(fetched, bool):
        fetched_at = datetime.fromtimestamp(fetched, timezone.utc).isoformat()
    return StatsAsOf(
        fetched_at=fetched_at,
        through_date=through or None,
        age_hours=age if isinstance(age, (int, float)) else None,
        stale=fetched_at is None or (isinstance(age, (int, float)) and age > _STALE_HOURS),
    )


def _allowed(row: dict[str, Any]) -> TeamAllowed:
    return TeamAllowed(
        **{key: row.get(key) for key in TeamAllowed.model_fields}
    )


def _float(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool) or raw == "":
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if value == value else None
