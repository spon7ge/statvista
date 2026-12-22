from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.domains.nfl.schemas_scoreboard import GameStatus

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)


class NflGameDetailTeam(BaseModel):
    model_config = _RESPONSE_CONFIG

    id: str
    abbrev: str
    name: str
    score: int | None
    color: str
    logo_url: str | None = None
    record: str | None = None


class NflGameDetailOfficial(BaseModel):
    model_config = _RESPONSE_CONFIG

    name: str
    order: int
    position: str | None = None


class NflGameDetailLineScore(BaseModel):
    model_config = _RESPONSE_CONFIG

    periods: list[str]
    away: list[int | None]
    home: list[int | None]


class NflGameDetailSituation(BaseModel):
    model_config = _RESPONSE_CONFIG

    possession_team_id: str | None = None
    down: int | None = None
    distance: int | None = None
    yard_line: int | None = None
    yards_to_endzone: int | None = None
    down_distance_text: str | None = None
    possession_text: str | None = None
    last_play_text: str | None = None


class NflGameDetailScoringPlay(BaseModel):
    model_config = _RESPONSE_CONFIG

    id: str
    team_id: str | None = None
    text: str
    period: int
    clock: str
    away_score: int
    home_score: int


class NflGameDetailDrive(BaseModel):
    model_config = _RESPONSE_CONFIG

    id: str
    team_id: str | None = None
    description: str
    result: str
    yards: int | None = None
    plays: int | None = None
    time_elapsed: str | None = None
    is_score: bool = False
    is_current: bool = False


class NflGameDetailWinProbabilityPoint(BaseModel):
    model_config = _RESPONSE_CONFIG

    id: str
    period: int
    clock: str
    away_score: int
    home_score: int
    away_win_pct: int
    home_win_pct: int
    team_id: str | None = None


class NflGameDetailWinProbability(BaseModel):
    model_config = _RESPONSE_CONFIG

    home_win_pct: int
    timeline: list[NflGameDetailWinProbabilityPoint]


class NflGameDetailBoxAthlete(BaseModel):
    model_config = _RESPONSE_CONFIG

    name: str
    espn_athlete_id: str | None = None
    headshot_url: str | None = None
    stats: list[str]


class NflGameDetailBoxGroup(BaseModel):
    model_config = _RESPONSE_CONFIG

    name: Literal["passing", "rushing", "receiving"]
    columns: list[str]
    athletes: list[NflGameDetailBoxAthlete]


class NflGameDetailBoxScore(BaseModel):
    model_config = _RESPONSE_CONFIG

    away: list[NflGameDetailBoxGroup]
    home: list[NflGameDetailBoxGroup]


class NflGameDetailTeamStat(BaseModel):
    model_config = _RESPONSE_CONFIG

    key: str
    label: str
    away_value: str
    home_value: str


class NflGameDetail(BaseModel):
    model_config = _RESPONSE_CONFIG

    espn_event_id: str
    league: Literal["nfl"] = "nfl"
    status: GameStatus
    status_label: str
    game_date: str | None = None
    venue: str | None = None
    venue_city: str | None = None
    venue_state: str | None = None
    broadcast: str | None = None
    officials: list[NflGameDetailOfficial] | None = None
    away: NflGameDetailTeam
    home: NflGameDetailTeam
    line_score: NflGameDetailLineScore | None = None
    situation: NflGameDetailSituation | None = None
    last_play_text: str | None = None
    scoring_plays: list[NflGameDetailScoringPlay]
    drives: list[NflGameDetailDrive]
    win_probability: NflGameDetailWinProbability | None = None
    box_score: NflGameDetailBoxScore | None = None
    team_stats: list[NflGameDetailTeamStat]
    fetched_at: str
