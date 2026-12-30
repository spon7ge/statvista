"""Response for GET /api/mlb/players/{player_slug}/profile."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)

MlbPlayerRole = Literal["hitting", "pitching", "two-way"]


class MlbPlayerProfileBio(BaseModel):
    model_config = _RESPONSE_CONFIG

    position: str | None = None
    jersey: str | None = None
    birth_date: str | None = None
    age: int | None = None
    height: str | None = None
    weight: str | None = None
    experience_years: int | None = None


class MlbPlayerStatFields(BaseModel):
    model_config = _RESPONSE_CONFIG

    gp: int
    avg: float | None = None
    obp: float | None = None
    slg: float | None = None
    ops: float | None = None
    hr: int | None = None
    rbi: int | None = None
    sb: int | None = None
    r: int | None = None
    h: int | None = None
    ab: int | None = None
    bb: int | None = None
    so: int | None = None
    era: float | None = None
    whip: float | None = None
    ip: str | None = None
    w: int | None = None
    l: int | None = None
    sv: int | None = None
    gs: int | None = None
    k9: float | None = None
    bb9: float | None = None


class MlbPlayerProfileSeason(MlbPlayerStatFields):
    label: str


class MlbPlayerAdvancedStats(BaseModel):
    model_config = _RESPONSE_CONFIG

    ops: float | None = None
    iso: float | None = None
    babip: float | None = None
    bb_pct: float | None = None
    k_pct: float | None = None
    fip: float | None = None
    k9: float | None = None
    bb9: float | None = None
    hr9: float | None = None
    whip: float | None = None


class MlbPlayerProfileSeasonLine(MlbPlayerStatFields):
    label: str
    team_abbrev: str | None = None
    advanced: MlbPlayerAdvancedStats | None = None


class MlbPlayerProfileSplitLine(MlbPlayerStatFields):
    label: str


class MlbPlayerProfileSplitGroup(BaseModel):
    model_config = _RESPONSE_CONFIG

    title: str
    rows: list[MlbPlayerProfileSplitLine] = Field(default_factory=list)


class MlbPlayerProfileGame(BaseModel):
    model_config = _RESPONSE_CONFIG

    date: str
    home_away: Literal["home", "away"] | None = None
    opp: str | None = None
    wl: str | None = None
    team_score: int | None = None
    opp_score: int | None = None
    ab: int | None = None
    r: int | None = None
    h: int | None = None
    hr: int | None = None
    rbi: int | None = None
    bb: int | None = None
    so: int | None = None
    sb: int | None = None
    avg: float | None = None
    ip: str | None = None
    er: int | None = None
    era: float | None = None
    whip: float | None = None
    pitches: int | None = None
    decision: str | None = None


class MlbPlayerRoleSample(BaseModel):
    model_config = _RESPONSE_CONFIG

    season: MlbPlayerProfileSeason | None = None
    career: MlbPlayerStatFields | None = None
    l10: MlbPlayerStatFields | None = None
    seasons: list[MlbPlayerProfileSeasonLine] = Field(default_factory=list)
    splits: list[MlbPlayerProfileSplitGroup] = Field(default_factory=list)
    games: list[MlbPlayerProfileGame] = Field(default_factory=list)


class MlbPlayerProfileResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    name: str
    slug: str
    role: MlbPlayerRole
    team_abbrev: str | None = None
    team_name: str | None = None
    team_color: str | None = None
    team_alternate_color: str | None = None
    headshot_url: str | None = None
    bio: MlbPlayerProfileBio | None = None
    season: MlbPlayerProfileSeason | None = None
    career: MlbPlayerStatFields | None = None
    l10: MlbPlayerStatFields | None = None
    seasons: list[MlbPlayerProfileSeasonLine] = Field(default_factory=list)
    splits: list[MlbPlayerProfileSplitGroup] = Field(default_factory=list)
    games: list[MlbPlayerProfileGame] = Field(default_factory=list)
    hitting: MlbPlayerRoleSample | None = None
    pitching: MlbPlayerRoleSample | None = None
