"""Response for GET /api/nba/players/{player_slug}/logs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domains.nba.schemas_game_players import StatsAsOf

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)


class PlayerLogGame(BaseModel):
    model_config = _RESPONSE_CONFIG

    date: str
    game_id: str
    opp: str | None = None
    home_away: Literal["home", "away"] | None = None
    wl: str | None = None
    season_type: str | None = None
    min: float | None = None
    pts: float | None = None
    reb: float | None = None
    ast: float | None = None
    stl: float | None = None
    blk: float | None = None
    tov: float | None = None
    fgm: float | None = None
    fga: float | None = None
    fg3m: float | None = None
    fg3a: float | None = None
    ftm: float | None = None
    fta: float | None = None
    plus_minus: float | None = None


class PlayerLogsResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    player_key: str
    name: str
    team_abbrev: str | None = None
    games: list[PlayerLogGame] = Field(default_factory=list)
    stats_as_of: StatsAsOf
