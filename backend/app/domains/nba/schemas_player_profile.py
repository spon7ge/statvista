"""Response for GET /api/nba/players/{player_slug}/profile."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)


class PlayerProfileBio(BaseModel):
    model_config = _RESPONSE_CONFIG

    position: str | None = None
    jersey: str | None = None
    birth_date: str | None = None
    age: int | None = None
    height: str | None = None
    weight: str | None = None
    experience_years: int | None = None


class PlayerProfileAverages(BaseModel):
    model_config = _RESPONSE_CONFIG

    gp: int
    ppg: float | None = None
    rpg: float | None = None
    apg: float | None = None
    spg: float | None = None
    bpg: float | None = None
    mpg: float | None = None
    fg_pct: float | None = None
    fg3_pct: float | None = None
    ft_pct: float | None = None
    ts_pct: float | None = None


class PlayerProfileSeason(PlayerProfileAverages):
    label: str


class PlayerProfileAdvancedStats(BaseModel):
    model_config = _RESPONSE_CONFIG

    gp: int | None = None
    min: float | None = None
    off_rtg: float | None = None
    def_rtg: float | None = None
    net_rtg: float | None = None
    ast_pct: float | None = None
    ast_to: float | None = None
    ast_ratio: float | None = None
    oreb_pct: float | None = None
    dreb_pct: float | None = None
    reb_pct: float | None = None
    to_ratio: float | None = None
    efg_pct: float | None = None
    ts_pct: float | None = None
    usg_pct: float | None = None
    pace: float | None = None
    pie: float | None = None


class PlayerProfileSeasonLine(PlayerProfileAverages):
    label: str
    team_abbrev: str | None = None
    advanced: PlayerProfileAdvancedStats | None = None


class PlayerProfileSplitLine(BaseModel):
    model_config = _RESPONSE_CONFIG

    label: str
    gp: int
    mpg: float | None = None
    ppg: float | None = None
    rpg: float | None = None
    apg: float | None = None
    spg: float | None = None
    bpg: float | None = None
    fgm: float | None = None
    fga: float | None = None
    fg_pct: float | None = None
    fg3m: float | None = None
    fg3a: float | None = None
    fg3_pct: float | None = None
    ftm: float | None = None
    fta: float | None = None
    ft_pct: float | None = None
    ts_pct: float | None = None
    oreb: float | None = None
    dreb: float | None = None
    tov: float | None = None
    pf: float | None = None


class PlayerProfileSplitGroup(BaseModel):
    model_config = _RESPONSE_CONFIG

    title: str
    rows: list[PlayerProfileSplitLine] = Field(default_factory=list)


class PlayerProfileGame(BaseModel):
    model_config = _RESPONSE_CONFIG

    date: str
    home_away: Literal["home", "away"] | None = None
    opp: str | None = None
    wl: str | None = None
    team_score: int | None = None
    opp_score: int | None = None
    min: float | None = None
    pts: float | None = None
    reb: float | None = None
    oreb: float | None = None
    ast: float | None = None
    stl: float | None = None
    blk: float | None = None
    plus_minus: float | None = None
    tov: float | None = None
    pf: float | None = None
    fgm: float | None = None
    fga: float | None = None
    fg3m: float | None = None
    fg3a: float | None = None
    ftm: float | None = None
    fta: float | None = None
    ts_pct: float | None = None


class PlayerProfileResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    name: str
    slug: str
    team_abbrev: str | None = None
    team_name: str | None = None
    team_color: str | None = None
    team_alternate_color: str | None = None
    headshot_url: str | None = None
    bio: PlayerProfileBio | None = None
    season: PlayerProfileSeason | None = None
    career: PlayerProfileAverages | None = None
    l10: PlayerProfileAverages | None = None
    seasons: list[PlayerProfileSeasonLine] = Field(default_factory=list)
    splits: list[PlayerProfileSplitGroup] = Field(default_factory=list)
    games: list[PlayerProfileGame] = Field(default_factory=list)
