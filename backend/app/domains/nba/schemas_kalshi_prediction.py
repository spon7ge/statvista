"""Response schemas for GET /api/nba/games/{espn_event_id}/kalshi-prediction."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)

UnavailableReason = Literal["no_market", "no_prices", "kalshi_error", "not_pregame"]


class NbaKalshiPredictionPoint(BaseModel):
    model_config = _RESPONSE_CONFIG

    ts: int
    away_win_pct: float
    home_win_pct: float
    clock: str | None = None


class NbaKalshiPeriodMarker(BaseModel):
    model_config = _RESPONSE_CONFIG

    label: str
    start_ts: int


class NbaKalshiPrediction(BaseModel):
    model_config = _RESPONSE_CONFIG

    espn_event_id: str
    source_label: str
    kickoff: str | None = None
    as_of: str | None = None
    away_win_pct: float | None = None
    home_win_pct: float | None = None
    timeline: list[NbaKalshiPredictionPoint]
    period_markers: list[NbaKalshiPeriodMarker] = []
    unavailable_reason: UnavailableReason | None = None
