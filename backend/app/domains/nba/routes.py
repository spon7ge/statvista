from __future__ import annotations

import asyncio
import logging
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import ValidationError

from app.core.odds_api import get_closing_quotes
from app.domains.nba.game_detail import get_game_detail, is_valid_espn_event_id
from app.domains.nba.odds_lines import get_nba_odds_lines
from app.domains.nba.schemas_odds_lines import NbaOddsLinesResponse
from app.domains.nba.game_players import get_nba_game_players
from app.domains.nba.kalshi_prediction import get_kalshi_prediction
from app.domains.nba.player_logs import get_player_logs
from app.domains.nba.player_profile import EspnUnavailable, get_player_profile
from app.domains.nba.odds import NbaOddsResponse, get_today_odds
from app.domains.nba.prop_board import (
    UnknownBoardBookError,
    get_nba_prop_board,
)
from app.domains.nba.schemas_closing import ClosingOutcome, ClosingResponse
from app.domains.nba.schemas_game_detail import NbaGameDetail
from app.domains.nba.schemas_kalshi_prediction import NbaKalshiPrediction
from app.domains.nba.schemas_game_players import GamePlayersResponse
from app.domains.nba.schemas_player_logs import PlayerLogsResponse
from app.domains.nba.schemas_player_profile import PlayerProfileResponse
from app.domains.nba.schemas_prop_board import NbaPropBoardResponse
from app.domains.nba.schemas_scoreboard import NbaScoreboardResponse
from app.domains.nba.schemas_team_preview import NbaTeamPreviewResponse
from app.domains.nba.scoreboard import get_scoreboard_for_date, get_today_scoreboard
from app.domains.nba.team_preview import get_nba_team_preview

logger = logging.getLogger(__name__)

router = APIRouter(tags=["nba"])

_NO_STORE = {"Cache-Control": "no-store"}


@router.get("/nba/odds/today", response_model=NbaOddsResponse)
async def nba_odds_today(response: Response) -> NbaOddsResponse:
    response.headers["Cache-Control"] = "no-store"
    return await get_today_odds()


@router.get("/nba/odds/lines", response_model=NbaOddsLinesResponse)
async def nba_odds_lines(
    response: Response,
    date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
    away: str = Query(..., min_length=2, max_length=4),
    home: str = Query(..., min_length=2, max_length=4),
) -> NbaOddsLinesResponse:
    response.headers["Cache-Control"] = "no-store"
    return await asyncio.to_thread(get_nba_odds_lines, date, away, home)


@router.get("/nba/props/board", response_model=NbaPropBoardResponse)
async def nba_props_board(
    response: Response,
    book: str | None = Query(default=None),
    game_id: str | None = Query(default=None),
) -> NbaPropBoardResponse:
    response.headers["Cache-Control"] = "no-store"
    if game_id is not None and not is_valid_espn_event_id(game_id):
        raise HTTPException(
            status_code=422,
            detail="invalid game_id",
            headers=_NO_STORE,
        )
    try:
        return await get_nba_prop_board(book, game_id=game_id)
    except UnknownBoardBookError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"unknown book: {exc}",
            headers=_NO_STORE,
        ) from exc


@router.get("/nba/quotes/closing", response_model=ClosingResponse)
async def nba_quotes_closing(
    response: Response,
    date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> ClosingResponse:
    response.headers["Cache-Control"] = "private, max-age=600"
    raw = await asyncio.to_thread(get_closing_quotes, "nba", date)
    outcomes = []
    for row in raw:
        try:
            outcomes.append(ClosingOutcome.model_validate(row))
        except ValidationError:
            logger.warning("skipping an unreadable closing outcome")
    return ClosingResponse(league="nba", date=date, outcomes=outcomes)


@router.get("/nba/scoreboard", response_model=NbaScoreboardResponse)
async def nba_scoreboard_by_date(
    response: Response,
    date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> NbaScoreboardResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_scoreboard_for_date(date)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("NBA scoreboard unavailable for %s: %s", date, exc)
        raise HTTPException(
            status_code=502,
            detail="NBA scoreboard is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get("/nba/scoreboard/today", response_model=NbaScoreboardResponse)
async def nba_scoreboard_today(response: Response) -> NbaScoreboardResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_today_scoreboard()
    except HTTPException:
        raise
    except Exception as exc:
        # Any upstream or payload failure must surface as an uncacheable 502 so
        # clients never latch onto an error for the length of a cache TTL.
        logger.warning("NBA scoreboard unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NBA scoreboard is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get("/nba/games/{espn_event_id}", response_model=NbaGameDetail)
async def nba_game_detail(
    espn_event_id: str, response: Response
) -> NbaGameDetail:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_game_detail(espn_event_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail="Game not found",
            headers=_NO_STORE,
        ) from exc
    except Exception as exc:
        logger.warning("NBA game detail unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NBA game detail is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get(
    "/nba/games/{espn_event_id}/kalshi-prediction",
    response_model=NbaKalshiPrediction,
)
async def nba_kalshi_prediction(
    espn_event_id: str, response: Response
) -> NbaKalshiPrediction:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_kalshi_prediction(espn_event_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail="Game not found",
            headers=_NO_STORE,
        ) from exc
    except Exception as exc:
        logger.warning("NBA Kalshi prediction unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NBA game is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get("/nba/players/{player_slug}/profile", response_model=PlayerProfileResponse)
async def nba_player_profile(
    player_slug: str,
    response: Response,
) -> PlayerProfileResponse:
    response.headers["Cache-Control"] = "private, max-age=300"
    try:
        return await get_player_profile(player_slug)
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail="Player not found",
            headers=_NO_STORE,
        ) from exc
    except EspnUnavailable as exc:
        raise HTTPException(
            status_code=502,
            detail="Player is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get("/nba/players/{player_slug}/logs", response_model=PlayerLogsResponse)
async def nba_player_logs(
    player_slug: str,
    response: Response,
    limit: int = Query(default=20, ge=1, le=82),
) -> PlayerLogsResponse:
    response.headers["Cache-Control"] = "private, max-age=300"
    try:
        return await get_player_logs(player_slug, limit)
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail="Player not found",
            headers=_NO_STORE,
        ) from exc


@router.get(
    "/nba/games/{espn_event_id}/players",
    response_model=GamePlayersResponse,
)
async def nba_game_players(
    espn_event_id: str, response: Response
) -> GamePlayersResponse:
    response.headers["Cache-Control"] = "private, max-age=300"
    try:
        return await get_nba_game_players(espn_event_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail="Game not found",
            headers=_NO_STORE,
        ) from exc
    except Exception as exc:
        logger.warning("NBA game players unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NBA game players are temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get(
    "/nba/games/{espn_event_id}/team-preview",
    response_model=NbaTeamPreviewResponse,
)
async def nba_team_preview(
    espn_event_id: str,
    response: Response,
    side: Literal["away", "home"] = Query(...),
) -> NbaTeamPreviewResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_nba_team_preview(espn_event_id, side)
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail="Game not found",
            headers=_NO_STORE,
        ) from exc
    except Exception as exc:
        logger.warning("NBA team preview unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NBA team preview is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc
