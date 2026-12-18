"""One player's game log from the nightly cache.

The slug is the match key with spaces written as hyphens. A name the cache
does not have is a 404. This does not call stats.nba.com.
"""

from __future__ import annotations

from typing import Any

from app.domains.betting.player_match_keys import match_player_key
from app.domains.betting.season_log_cache import read_cached_logs, season_logs_status
from app.domains.betting.season_log_index import cached_player_index
from app.domains.nba.game_players import _float, _stats_as_of
from app.domains.nba.prop_board_form import opponent_abbrev_from_split
from app.domains.nba.schemas_player_logs import PlayerLogGame, PlayerLogsResponse


def player_key_from_slug(slug: str) -> str:
    return match_player_key(slug.replace("-", " "))


def get_player_logs(slug: str, limit: int) -> PlayerLogsResponse:
    key = player_key_from_slug(slug)
    if not key:
        raise LookupError("Player not found")
    logs = read_cached_logs("nba")
    status = season_logs_status("nba")
    indexed = cached_player_index(
        logs.get("player_base") or [],
        league="nba",
        bucket="player_base",
        fetched_at=status["fetched_at"],
    )
    rows = indexed.get(key) or []
    if not rows:
        raise LookupError("Player not found")
    competitive = [row for row in rows if row.get("SEASON_TYPE") != "Pre Season"] or rows
    newest = competitive[0]
    return PlayerLogsResponse(
        player_key=key,
        name=str(newest.get("PLAYER_NAME") or key),
        team_abbrev=str(newest.get("TEAM_ABBREVIATION") or "") or None,
        games=[_game(row) for row in competitive[:limit]],
        stats_as_of=_stats_as_of(status, logs.get("player_base") or []),
    )


def _game(row: dict[str, Any]) -> PlayerLogGame:
    matchup = str(row.get("MATCHUP") or "")
    if " vs" in matchup:
        side = "home"
    elif " @" in matchup:
        side = "away"
    else:
        side = None
    wl = str(row.get("WL") or "").upper()
    return PlayerLogGame(
        date=str(row.get("GAME_DATE") or "")[:10],
        game_id=str(row.get("GAME_ID") or ""),
        opp=opponent_abbrev_from_split(row),
        home_away=side,
        wl=wl or None,
        season_type=str(row.get("SEASON_TYPE") or "") or None,
        min=_float(row.get("MIN")),
        pts=_float(row.get("PTS")),
        reb=_float(row.get("REB")),
        ast=_float(row.get("AST")),
        stl=_float(row.get("STL")),
        blk=_float(row.get("BLK")),
        tov=_float(row.get("TOV")),
        fgm=_float(row.get("FGM")),
        fga=_float(row.get("FGA")),
        fg3m=_float(row.get("FG3M")),
        fg3a=_float(row.get("FG3A")),
        ftm=_float(row.get("FTM")),
        fta=_float(row.get("FTA")),
        plus_minus=_float(row.get("PLUS_MINUS")),
    )
