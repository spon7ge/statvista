"""Response schemas for GET /api/nba/games/{espn_event_id}/team-preview."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)

TeamLeaderKey = Literal["ppg", "rpg", "apg", "bpg", "spg"]


class NbaTeamLeaderCard(BaseModel):
    model_config = _RESPONSE_CONFIG
    key: TeamLeaderKey
    label: str
    rank: int | None = None
    value: str
    player_id: str
    last_name: str
    name: str
    headshot_url: str | None = None


class NbaTeamRosterRow(BaseModel):
    model_config = _RESPONSE_CONFIG
    player_id: str
    name: str
    jersey: str | None = None
    position: str | None = None
    gp: int | None = None
    gs: int | None = None
    min: str | None = None
    pts: str | None = None
    reb: str | None = None
    ast: str | None = None
    stl: str | None = None
    blk: str | None = None
    to: str | None = None
    fgm: str | None = None
    fga: str | None = None
    fg_pct: str | None = None
    fg3m: str | None = None
    fg3a: str | None = None
    fg3_pct: str | None = None
    ftm: str | None = None
    fta: str | None = None
    ft_pct: str | None = None
    oreb: str | None = None
    dreb: str | None = None
    pf: str | None = None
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
    plus_minus: str | None = None
    headshot_url: str | None = None


class NbaTeamPreviewTeam(BaseModel):
    model_config = _RESPONSE_CONFIG
    id: str
    abbrev: str
    name: str
    logo_url: str | None = None


class NbaTeamPreviewResponse(BaseModel):
    model_config = _RESPONSE_CONFIG
    side: Literal["away", "home"]
    team: NbaTeamPreviewTeam
    leaders: list[NbaTeamLeaderCard] = Field(default_factory=list)
    roster: list[NbaTeamRosterRow] = Field(default_factory=list)
