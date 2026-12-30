"""Response for GET /api/nfl/players/{player_slug}/profile."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)

PositionGroup = Literal["qb", "rb", "wr", "te", "def", "k", "p", "ret", "other"]


class NflPlayerProfileBio(BaseModel):
    model_config = _RESPONSE_CONFIG

    position: str | None = None
    jersey: str | None = None
    birth_date: str | None = None
    age: int | None = None
    height: str | None = None
    weight: str | None = None
    experience_years: int | None = None


class NflPlayerStatFields(BaseModel):
    model_config = _RESPONSE_CONFIG

    cmp: int | float | None = None
    att: int | float | None = None
    cmp_pct: float | None = None
    pass_yds: int | float | None = None
    pass_td: int | float | None = None
    ints: int | float | None = None
    rtg: float | None = None
    rush_att: int | float | None = None
    rush_yds: int | float | None = None
    avg: float | None = None
    rush_td: int | float | None = None
    rec: int | float | None = None
    tgt: int | float | None = None
    rec_yds: int | float | None = None
    rec_td: int | float | None = None
    tkl: int | float | None = None
    ast: int | float | None = None
    comb: int | float | None = None
    sack: int | float | None = None
    tfl: int | float | None = None
    pd: int | float | None = None
    fgm: int | float | None = None
    fga: int | float | None = None
    fg_pct: float | None = None
    lng: int | float | None = None
    xpm: int | float | None = None
    xpa: int | float | None = None
    pts: int | float | None = None
    punts: int | float | None = None
    punt_yds: int | float | None = None
    ret: int | float | None = None
    ret_yds: int | float | None = None
    ret_td: int | float | None = None


class NflPlayerProfileSeason(NflPlayerStatFields):
    label: str
    gp: int


class NflPlayerProfileCareer(NflPlayerStatFields):
    gp: int


class NflPlayerAdvancedStats(BaseModel):
    model_config = _RESPONSE_CONFIG

    pass_yards_per_att: float | None = None
    pass_td_pct: float | None = None
    pass_int_pct: float | None = None
    sack_pct: float | None = None
    pass_yards_per_game: float | None = None
    epa: float | None = None
    cpoe: float | None = None
    touches: float | None = None
    scrimmage_yards: float | None = None
    yards_per_touch: float | None = None
    scrimmage_yards_per_game: float | None = None
    catch_pct: float | None = None
    rec_yards_per_target: float | None = None
    rec_yards_per_game: float | None = None
    rec_td_pct: float | None = None
    target_share: float | None = None
    fumbles_lost: float | None = None
    tackles_per_game: float | None = None
    sacks_per_game: float | None = None
    forced_fumbles: float | None = None
    fumble_recoveries: float | None = None
    interception_yards: float | None = None
    long_fg_pct: float | None = None
    xp_pct: float | None = None
    kicking_points_per_game: float | None = None
    net_punt_avg: float | None = None
    punt_inside20_pct: float | None = None
    punts_per_game: float | None = None
    yards_per_return: float | None = None
    return_yards_per_game: float | None = None
    return_td_pct: float | None = None


class NflPlayerProfileSeasonLine(NflPlayerStatFields):
    label: str
    team_abbrev: str | None = None
    gp: int
    advanced: NflPlayerAdvancedStats | None = None


class NflPlayerProfileSplitLine(NflPlayerStatFields):
    label: str
    gp: int


class NflPlayerProfileSplitGroup(BaseModel):
    model_config = _RESPONSE_CONFIG

    title: str
    rows: list[NflPlayerProfileSplitLine] = Field(default_factory=list)


class NflPlayerProfileGame(NflPlayerStatFields):
    date: str
    week: int | None = None
    home_away: Literal["home", "away"] | None = None
    opp: str | None = None
    wl: str | None = None
    team_score: int | None = None
    opp_score: int | None = None


class NflPlayerProfileNextGame(BaseModel):
    model_config = _RESPONSE_CONFIG

    opp: str
    opp_name: str | None = None
    home_away: Literal["home", "away"]
    status: Literal["scheduled", "live", "halftime"]


class NflPlayerProfileResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    name: str
    slug: str
    team_abbrev: str | None = None
    team_name: str | None = None
    team_color: str | None = None
    team_alternate_color: str | None = None
    headshot_url: str | None = None
    position_group: PositionGroup
    bio: NflPlayerProfileBio | None = None
    season: NflPlayerProfileSeason | None = None
    career: NflPlayerProfileCareer | None = None
    l10: NflPlayerProfileSeason | None = None
    seasons: list[NflPlayerProfileSeasonLine] = Field(default_factory=list)
    splits: list[NflPlayerProfileSplitGroup] = Field(default_factory=list)
    games: list[NflPlayerProfileGame] = Field(default_factory=list)
    next_game: NflPlayerProfileNextGame | None = None
