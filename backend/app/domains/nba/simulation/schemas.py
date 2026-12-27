"""Request and response models for NBA simulations."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)


class EngineInfo(BaseModel):
    model_config = _RESPONSE_CONFIG

    mode: str
    is_placeholder: bool
    supports_score_target: bool = False
    uses_market_lines: bool = False
    runs: int = 10000
    data_date: str | None = None
    data_stale: bool = False
    custom_runs: bool = False
    game_bets: bool = False


class SimulationPlayer(BaseModel):
    model_config = _RESPONSE_CONFIG

    key: str
    name: str
    position: str | None = None
    starter: bool
    gtd: bool = False
    injury_status: str | None = None
    default_minutes: float
    in_rotation: bool = True
    pts: float | None = None
    reb: float | None = None
    ast: float | None = None


class SimulationTeamSetup(BaseModel):
    model_config = _RESPONSE_CONFIG

    abbrev: str
    name: str
    players: list[SimulationPlayer]


class SimulationSetupResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    espn_event_id: str
    status: str
    start_time_et: str | None = None
    game_date: str | None = None
    away: SimulationTeamSetup
    home: SimulationTeamSetup
    market_margin: float | None = None
    market_total: float | None = None
    books: list[str] = Field(default_factory=list)
    engine: EngineInfo


class ScoreTargetIn(BaseModel):
    home_margin: float
    total: float


class SimulationRunRequest(BaseModel):
    minutes: dict[str, float] = Field(default_factory=dict)
    score: ScoreTargetIn | None = None
    score_mode: Literal["vegas", "model", "custom"] | None = None
    starters: dict[Literal["away", "home"], list[str]] | None = None


class HistBin(BaseModel):
    model_config = _RESPONSE_CONFIG

    start: float
    end: float
    count: int


class BoxScoreRow(BaseModel):
    model_config = _RESPONSE_CONFIG

    key: str
    name: str
    team: Literal["away", "home"]
    minutes: float
    pts: float
    reb: float
    ast: float
    threes: float
    pts_p10: float
    pts_p90: float


class SimulationRunResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    run_id: str
    runs: int
    as_of: str
    engine: EngineInfo
    setup: dict
    away_score: float
    home_score: float
    away_score_p10: float | None = None
    away_score_p90: float | None = None
    home_score_p10: float | None = None
    home_score_p90: float | None = None
    away_win_pct: float
    home_win_pct: float
    home_margin: float
    total: float
    cover_pct: float | None = None
    over_pct: float | None = None
    market_margin: float | None = None
    market_total: float | None = None
    margin_hist: list[HistBin]
    total_hist: list[HistBin]
    box_score: list[BoxScoreRow]
    lineup_changed: bool = False
    odds_as_of: str | None = None
    data_date: str | None = None
    data_stale: bool = False
    unmatched: list[str] = Field(default_factory=list)
    score_mode: Literal["vegas", "model", "custom"] = "model"
    updating: bool = False
    actual_away_score: int | None = None
    actual_home_score: int | None = None
    close_margin: float | None = None
    close_total: float | None = None


class BestPrice(BaseModel):
    model_config = _RESPONSE_CONFIG

    book: str
    american: int


class SimulationBetRow(BaseModel):
    model_config = _RESPONSE_CONFIG

    kind: str
    market: str
    bet: str
    player_key: str | None = None
    player_name: str | None = None
    stat: str | None = None
    side: str
    line: float
    book: str
    american: int
    ev: float
    ev_error: float = 0.0
    simulated: float
    implied: float
    best_price: BestPrice


class SimulationBetsResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    run_id: str
    book: str
    as_of: str | None = None
    stale: bool = False
    stale_message: str | None = None
    props_unavailable: bool = False
    props_message: str | None = None
    lineup_changed: bool = False
    score_targeted: bool = False
    updating: bool = False
    bets: list[SimulationBetRow] = Field(default_factory=list)


class SimulationListedTeam(BaseModel):
    model_config = _RESPONSE_CONFIG

    abbrev: str
    name: str
    logo_url: str | None = None


class SimulationListedGame(BaseModel):
    model_config = _RESPONSE_CONFIG

    id: str
    espn_event_id: str
    start_time_et: str
    game_date: str
    status: str = "scheduled"
    away: SimulationListedTeam
    home: SimulationListedTeam
    away_score: int | None = None
    home_score: int | None = None
    model_away_score: float | None = None
    model_home_score: float | None = None
    close_margin: float | None = None
    close_total: float | None = None
    pregame_saved: bool = False


class SimulationGamesResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    date: str | None = None
    games: list[SimulationListedGame] = Field(default_factory=list)


class OneGamePlayer(BaseModel):
    model_config = _RESPONSE_CONFIG

    key: str
    name: str
    team: Literal["away", "home"]
    minutes: float
    points: int = 0
    rebounds: int = 0
    assists: int = 0
    threes: int = 0


class SimulationGameResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    run_id: str
    n: int
    away_score: int
    home_score: int
    players: list[OneGamePlayer]
