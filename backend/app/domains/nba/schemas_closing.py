"""Closing lines proxied from the odds API. The browser never sees that token."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)


class ClosingPrice(BaseModel):
    model_config = _RESPONSE_CONFIG

    quote_key: str
    line: float | None = None
    price_american: int | None = None
    is_main: bool | None = None
    scraped_at: str


class ClosingOutcome(BaseModel):
    model_config = _RESPONSE_CONFIG

    book: str
    book_event_id: str | None = None
    market_raw: str
    subject_name: str | None = None
    side: str
    home_team: str | None = None
    away_team: str | None = None
    open: ClosingPrice | None = None
    closing: ClosingPrice | None = None
    moves: int = 0


class ClosingResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    league: str
    date: str
    outcomes: list[ClosingOutcome] = Field(default_factory=list)
