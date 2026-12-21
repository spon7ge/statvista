from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

GameStatus = Literal["scheduled", "live", "halftime", "final"]

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)


class NflTeam(BaseModel):
    model_config = _RESPONSE_CONFIG

    abbrev: str
    name: str
    score: int | None = None
    record: str | None = None
    logo_url: str | None = None


class NflGame(BaseModel):
    model_config = _RESPONSE_CONFIG

    id: str
    espn_event_id: str | None = None
    league: Literal["nfl"] = "nfl"
    status: GameStatus
    status_label: str
    away: NflTeam
    home: NflTeam
    start_time_et: str
    venue: str | None = None
    venue_city: str | None = None


class NflScoreboardResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    date: str = Field(description="YYYY-MM-DD in America/New_York")
    games: list[NflGame]
    fetched_at: str


class NflScoreboardDatesResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    dates: list[str]
    fetched_at: str
