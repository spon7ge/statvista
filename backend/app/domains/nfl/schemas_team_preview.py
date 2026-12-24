"""Response schemas for GET /api/nfl/games/{espn_event_id}/team-preview."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)

TeamLeaderKey = Literal["pass_yds", "rush_yds", "rec_yds", "sacks", "tackles"]


class NflTeamLeaderCard(BaseModel):
    model_config = _RESPONSE_CONFIG
    key: TeamLeaderKey
    label: str
    rank: int | None = None
    value: str
    player_id: str
    name: str
    last_name: str
    headshot_url: str | None = None


class NflTeamRosterRow(BaseModel):
    model_config = _RESPONSE_CONFIG
    player_id: str
    name: str
    jersey: str | None = None
    position: str | None = None
    gp: int | None = None
    pass_cmp: str | None = None
    pass_att: str | None = None
    pass_pct: str | None = None
    pass_att_g: str | None = None
    pass_yds: str | None = None
    pass_avg: str | None = None
    pass_yds_g: str | None = None
    pass_td: str | None = None
    ints: str | None = None
    pass_rtg: str | None = None
    pass_td_pct: str | None = None
    pass_int_pct: str | None = None
    pass_lng: str | None = None
    pass_sck: str | None = None
    pass_sck_yds: str | None = None
    rush_att: str | None = None
    rush_att_g: str | None = None
    rush_yds: str | None = None
    rush_ypc: str | None = None
    rush_yds_g: str | None = None
    rush_td: str | None = None
    rush_lng: str | None = None
    rec: str | None = None
    rec_tgt: str | None = None
    rec_g: str | None = None
    rec_yds: str | None = None
    rec_avg: str | None = None
    rec_yds_g: str | None = None
    rec_td: str | None = None
    rec_lng: str | None = None
    scrim_plays: str | None = None
    scrim_yds: str | None = None
    tackles: str | None = None
    sacks: str | None = None
    def_tkl: str | None = None
    def_ast: str | None = None
    def_comb: str | None = None
    def_tfl: str | None = None
    def_pdef: str | None = None
    def_int: str | None = None
    def_int_yds: str | None = None
    def_int_avg: str | None = None
    def_td: str | None = None
    def_int_lng: str | None = None
    headshot_url: str | None = None


class NflTeamPreviewTeam(BaseModel):
    model_config = _RESPONSE_CONFIG
    id: str
    abbrev: str
    name: str
    logo_url: str | None = None


class NflTeamPreviewResponse(BaseModel):
    model_config = _RESPONSE_CONFIG
    side: Literal["away", "home"]
    team: NflTeamPreviewTeam
    leaders: list[NflTeamLeaderCard] = Field(default_factory=list)
    roster: list[NflTeamRosterRow] = Field(default_factory=list)
