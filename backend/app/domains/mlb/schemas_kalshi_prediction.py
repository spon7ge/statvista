"""Response schemas for GET /api/mlb/games/{game_pk}/kalshi-prediction."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)

UnavailableReason = Literal["no_market", "no_prices", "kalshi_error", "not_pregame"]


class MlbKalshiPredictionPoint(BaseModel):
    model_config = _RESPONSE_CONFIG

    ts: int
    away_win_pct: float
    home_win_pct: float
    clock: str | None = None


class MlbKalshiPeriodMarker(BaseModel):
    model_config = _RESPONSE_CONFIG

    label: str
    start_ts: int


class MlbKalshiPrediction(BaseModel):
    model_config = _RESPONSE_CONFIG

    mlb_game_pk: str
    source_label: str
    kickoff: str | None = None
    as_of: str | None = None
    away_win_pct: float | None = None
    home_win_pct: float | None = None
    timeline: list[MlbKalshiPredictionPoint]
    period_markers: list[MlbKalshiPeriodMarker] = []
    unavailable_reason: UnavailableReason | None = None
