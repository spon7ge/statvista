"""Response for GET /api/nba/games/{espn_event_id}/players."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domains.nba.schemas_team_preview import NbaTeamLeaderCard

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)


class StatLine(BaseModel):
    model_config = _RESPONSE_CONFIG

    gp: int | None = None
    min: float | None = None
    pts: float | None = None
    reb: float | None = None
    ast: float | None = None
    stl: float | None = None
    blk: float | None = None
    tov: float | None = None
    fg_pct: float | None = None
    fg3m: float | None = None
    fg3_pct: float | None = None
    ft_pct: float | None = None
    pra: float | None = None


class PlayerAdvanced(BaseModel):
    model_config = _RESPONSE_CONFIG

    usg_pct: str | None = None
    efg_pct: str | None = None
    ts_pct: str | None = None
    ast_pct: str | None = None
    ast_to: str | None = None
    oreb_pct: str | None = None
    dreb_pct: str | None = None
    reb_pct: str | None = None
    tov_pct: str | None = None
    off_rtg: str | None = None
    def_rtg: str | None = None
    net_rtg: str | None = None
    pie: str | None = None


class LastGame(BaseModel):
    model_config = _RESPONSE_CONFIG

    date: str
    opp: str | None = None
    home_away: Literal["home", "away"] | None = None
    min: float | None = None
    pts: float | None = None
    reb: float | None = None
    ast: float | None = None
    fg3m: float | None = None
    pra: float | None = None


class GamePlayerRow(BaseModel):
    model_config = _RESPONSE_CONFIG

    player_key: str
    espn_athlete_id: str
    name: str
    jersey: str | None = None
    position: str | None = None
    headshot_url: str | None = None
    injury_status: str | None = None
    season: StatLine | None = None
    l5: StatLine | None = None
    l10: StatLine | None = None
    advanced: PlayerAdvanced | None = None
    last_game: LastGame | None = None


class TeamAllowed(BaseModel):
    model_config = _RESPONSE_CONFIG

    pts: float | None = None
    pts_rank: int | None = None
    reb: float | None = None
    reb_rank: int | None = None
    ast: float | None = None
    ast_rank: int | None = None
    fg3m: float | None = None
    fg3m_rank: int | None = None


class TeamForm(BaseModel):
    model_config = _RESPONSE_CONFIG

    record: str | None = None
    last_10: str | None = None
    home: str | None = None
    away: str | None = None


class GamePlayersTeam(BaseModel):
    model_config = _RESPONSE_CONFIG

    id: str
    abbrev: str
    name: str
    logo_url: str | None = None
    form: TeamForm
    allowed: TeamAllowed


class GameTeamPlayers(BaseModel):
    model_config = _RESPONSE_CONFIG

    side: Literal["away", "home"]
    team: GamePlayersTeam
    leaders: list[NbaTeamLeaderCard] = Field(default_factory=list)
    players: list[GamePlayerRow] = Field(default_factory=list)


class StatsAsOf(BaseModel):
    model_config = _RESPONSE_CONFIG

    fetched_at: str | None = None
    through_date: str | None = None
    age_hours: float | None = None
    stale: bool


class GamePlayersResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    espn_event_id: str
    as_of_date: str
    stats_as_of: StatsAsOf
    away: GameTeamPlayers
    home: GameTeamPlayers
    warnings: list[str] = Field(default_factory=list)
