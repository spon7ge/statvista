"""Response schemas for GET /api/tennis/props/board."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Side = Literal["win", "cover", "over", "under"]
HomeAway = Literal["home", "away"]
_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)


@dataclass(frozen=True)
class TennisBoardQuote:
    player_name: str
    player_key: str
    stat: str
    line: float | None
    book: str
    side: str
    american: int | None
    opponent: str | None
    start_time: str | None


class TennisPropBoardBookChip(BaseModel):
    model_config = _RESPONSE_CONFIG

    book: str
    american: int | None = None
    url: str | None = None
    # Unused on the board (Odds shows raw implied from `american`). Always null.
    devig_pct: int | None = None
    # This book's main; on a board row it equals the row line.
    line: float | None = None
    over_american: int | None = None
    under_american: int | None = None


class HitCount(BaseModel):
    model_config = _RESPONSE_CONFIG

    hits: int
    n: int


class GameValue(BaseModel):
    model_config = _RESPONSE_CONFIG

    date: str
    opp: str | None = None
    home_away: HomeAway | None = None
    value: float | None = None
    min: float | None = None
    low_min: bool = False


class TennisPropBoardRow(BaseModel):
    model_config = _RESPONSE_CONFIG

    player_key: str | None = None
    player_name: str
    headshot_url: str | None = None
    opponent_abbrev: str | None = None
    stat: str
    market_label: str
    side: Side
    line: float | None = None
    game_start_at: datetime | None = None
    anchor: TennisPropBoardBookChip
    books: list[TennisPropBoardBookChip] = Field(default_factory=list)
    # Average no-vig probability of this side. Null when the other side is missing.
    fair_pct: int | None = None
    ip_pct: int | None = None
    hit_l5: int | None = None
    hit_l10: int | None = None
    hit_l15: int | None = None
    hit_h2h: int | None = None
    hits_l10: HitCount | None = None
    hits_h2h: HitCount | None = None
    last10: list[GameValue] = Field(default_factory=list)


class TennisPropBoardResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    as_of: datetime
    warnings: list[str] = Field(default_factory=list)
    rows: list[TennisPropBoardRow] = Field(default_factory=list)
