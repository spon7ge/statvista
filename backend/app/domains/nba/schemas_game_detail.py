from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.domains.nba.schemas_scoreboard import GameStatus

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)

__all__ = [
    "GameDetailBoxScore",
    "GameDetailBoxScorePlayer",
    "GameDetailInjuries",
    "GameDetailInjury",
    "GameDetailLatestPlay",
    "GameDetailLineScore",
    "GameDetailMatchupPrediction",
    "GameDetailOfficial",
    "GameDetailPlay",
    "GameDetailProjectedStarters",
    "GameDetailSeasonLeader",
    "GameDetailSeasonLeaders",
    "GameDetailShot",
    "GameDetailStarter",
    "GameDetailTeam",
    "GameDetailTeamStat",
    "GameDetailWinProbability",
    "GameDetailWinProbabilityPoint",
    "GameStatus",
    "NbaGameDetail",
    "NbaGameLeaderCard",
    "NbaGameLeaders",
    "NbaHotStreakPlayer",
    "NbaHotStreaks",
    "NbaSeasonTeamStatLine",
    "NbaSeasonTeamStatsPair",
]


class GameDetailTeam(BaseModel):
    model_config = _RESPONSE_CONFIG

    id: str
    abbrev: str
    name: str
    score: int | None
    color: str
    alternate_color: str | None = None
    logo_url: str | None = None
    record: str | None = None
    last_10: str | None = None


class NbaSeasonTeamStatLine(BaseModel):
    model_config = _RESPONSE_CONFIG

    pts: float | None = None
    fg_pct: str | None = None
    fg3_pct: str | None = None
    ft_pct: str | None = None
    reb: float | None = None
    ast: float | None = None
    stl: float | None = None
    blk: float | None = None
    to: float | None = None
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
    pace: str | None = None
    pie: str | None = None
    pts_rank: int | None = None
    fg_pct_rank: int | None = None
    fg3_pct_rank: int | None = None
    ft_pct_rank: int | None = None
    reb_rank: int | None = None
    ast_rank: int | None = None
    stl_rank: int | None = None
    blk_rank: int | None = None
    to_rank: int | None = None
    efg_pct_rank: int | None = None
    ts_pct_rank: int | None = None
    ast_pct_rank: int | None = None
    ast_to_rank: int | None = None
    oreb_pct_rank: int | None = None
    dreb_pct_rank: int | None = None
    reb_pct_rank: int | None = None
    tov_pct_rank: int | None = None
    off_rtg_rank: int | None = None
    def_rtg_rank: int | None = None
    net_rtg_rank: int | None = None
    pace_rank: int | None = None
    pie_rank: int | None = None


class NbaSeasonTeamStatsPair(BaseModel):
    model_config = _RESPONSE_CONFIG

    away: NbaSeasonTeamStatLine
    home: NbaSeasonTeamStatLine


class NbaGameLeaderCard(BaseModel):
    model_config = _RESPONSE_CONFIG

    key: Literal["ppg", "rpg", "apg"]
    label: str
    rank: int | None = None
    value: str
    player_id: str
    last_name: str
    name: str
    team_abbrev: str
    side: Literal["away", "home"]
    headshot_url: str | None = None


class NbaGameLeaders(BaseModel):
    model_config = _RESPONSE_CONFIG

    leaders: list[NbaGameLeaderCard]


class NbaHotStreakPlayer(BaseModel):
    model_config = _RESPONSE_CONFIG

    stat: Literal["pts", "reb", "ast", "fg3m", "blk", "stl"]
    label: str
    player_id: str | None = None
    player_key: str
    name: str
    team_abbrev: str
    side: Literal["away", "home"]
    headshot_url: str | None = None
    last5_avg: str
    season_avg: str
    diff: str
    games: list[float]


class NbaHotStreaks(BaseModel):
    model_config = _RESPONSE_CONFIG

    players: list[NbaHotStreakPlayer]


class GameDetailShot(BaseModel):
    id: str
    team_id: str
    player_name: str
    made: bool
    x: float
    y: float
    period: int
    clock: str


class GameDetailPlay(BaseModel):
    id: str
    team_id: str | None
    period: int
    clock: str
    text: str
    scoring: bool
    away_score: int
    home_score: int
    shooting: bool


class GameDetailLatestPlay(BaseModel):
    id: str
    clock: str
    period: int
    text: str
    team_id: str | None


class GameDetailWinProbabilityPoint(BaseModel):
    id: str
    period: int
    clock: str
    away_score: int
    home_score: int
    away_win_pct: int
    home_win_pct: int
    team_id: str | None


class GameDetailTeamStat(BaseModel):
    key: str
    label: str
    away_value: int
    home_value: int
    away_display: str | None = None
    home_display: str | None = None


class GameDetailWinProbability(BaseModel):
    summary: str | None
    timeline: list[GameDetailWinProbabilityPoint]
    team_stats: list[GameDetailTeamStat]


class GameDetailMatchupPrediction(BaseModel):
    away_win_pct: int
    home_win_pct: int
    source_label: str


class GameDetailStarter(BaseModel):
    jersey: str | None
    name: str
    position: str | None
    gtd: bool = False


class GameDetailProjectedStarters(BaseModel):
    note: str
    away: list[GameDetailStarter]
    home: list[GameDetailStarter]


class GameDetailSeasonLeader(BaseModel):
    stat: Literal["points", "assists", "rebounds"]
    label: str
    name: str
    value: str


class GameDetailSeasonLeaders(BaseModel):
    away: list[GameDetailSeasonLeader]
    home: list[GameDetailSeasonLeader]


class GameDetailInjury(BaseModel):
    name: str
    position: str | None
    status: str
    detail: str | None


class GameDetailInjuries(BaseModel):
    away: list[GameDetailInjury]
    home: list[GameDetailInjury]


class GameDetailOfficial(BaseModel):
    model_config = _RESPONSE_CONFIG

    name: str
    order: int


class GameDetailLineScore(BaseModel):
    model_config = _RESPONSE_CONFIG

    periods: list[str]
    away: list[int | None]
    home: list[int | None]


class GameDetailBoxScorePlayer(BaseModel):
    name: str
    did_not_play: bool
    values: list[str]
    espn_athlete_id: str | None = None
    starter: bool = False
    dnp_reason: str | None = None
    player_key: str = ""


class GameDetailBoxScore(BaseModel):
    columns: list[str]
    away: list[GameDetailBoxScorePlayer]
    home: list[GameDetailBoxScorePlayer]
    away_totals: list[str] | None = None
    home_totals: list[str] | None = None


class NbaGameDetail(BaseModel):
    espn_event_id: str
    league: Literal["nba"] = "nba"
    status: GameStatus
    status_label: str
    venue: str | None
    game_date: str | None = None
    kickoff: str | None = None
    broadcast: str | None = None
    venue_city: str | None = None
    venue_state: str | None = None
    officials: list[GameDetailOfficial] | None = None
    away: GameDetailTeam
    home: GameDetailTeam
    fg_made: int
    fg_attempted: int
    latest_play: GameDetailLatestPlay | None
    shots: list[GameDetailShot]
    plays: list[GameDetailPlay]
    win_probability: GameDetailWinProbability | None
    matchup_prediction: GameDetailMatchupPrediction | None
    projected_starters: GameDetailProjectedStarters | None
    season_leaders: GameDetailSeasonLeaders | None
    season_team_stats: NbaSeasonTeamStatsPair | None = None
    game_leaders: NbaGameLeaders | None = None
    hot_streaks: NbaHotStreaks | None = None
    injuries: GameDetailInjuries | None
    line_score: GameDetailLineScore | None = None
    box_score: GameDetailBoxScore | None
    fetched_at: str
