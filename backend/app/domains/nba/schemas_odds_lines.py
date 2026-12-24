"""Open and latest NBA team lines for one matchup."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.odds import WnbaOddsBoard

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)


class NbaOddsLinesBook(BaseModel):
    model_config = _RESPONSE_CONFIG

    sportsbook: str
    open: WnbaOddsBoard | None = None
    latest: WnbaOddsBoard | None = None
    latest_at: str | None = None


class NbaOddsLinesResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    books: list[NbaOddsLinesBook] = Field(default_factory=list)
