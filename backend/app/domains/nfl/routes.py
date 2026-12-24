from __future__ import annotations

import asyncio
import logging

from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response

from app.domains.nba.schemas_prop_board import NbaPropBoardResponse
from app.domains.nfl import scoreboard as nfl_scoreboard
from app.domains.nfl.game_detail import get_game_detail
from app.domains.nfl.kalshi_prediction import get_kalshi_prediction
from app.domains.nba.schemas_odds_lines import NbaOddsLinesResponse
from app.domains.nfl.odds import NflOddsResponse, get_today_odds
from app.domains.nfl.odds_lines import get_nfl_odds_lines
from app.domains.nfl.player_profile import EspnUnavailable, get_player_profile
from app.domains.nfl.prop_board import UnknownBoardBookError, get_nfl_prop_board
from app.domains.nfl.schemas_player_profile import NflPlayerProfileResponse
from app.domains.nfl.schemas_game_detail import NflGameDetail
from app.domains.nfl.schemas_kalshi_prediction import NflKalshiPrediction
from app.domains.nfl.schemas_scoreboard import (
    NflScoreboardDatesResponse,
    NflScoreboardResponse,
)
from app.domains.nfl.schemas_team_preview import NflTeamPreviewResponse
from app.domains.nfl.team_preview import get_nfl_team_preview
from app.domains.nfl.scoreboard import (
    get_scoreboard_for_date,
    get_today_scoreboard,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["nfl"])

_NO_STORE = {"Cache-Control": "no-store"}


@router.get("/nfl/odds/today", response_model=NflOddsResponse)
async def nfl_odds_today(response: Response) -> NflOddsResponse:
    response.headers["Cache-Control"] = "no-store"
    return await get_today_odds()


@router.get("/nfl/odds/lines", response_model=NbaOddsLinesResponse)
async def nfl_odds_lines(
    response: Response,
    date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
    away: str = Query(..., min_length=2, max_length=4),
    home: str = Query(..., min_length=2, max_length=4),
) -> NbaOddsLinesResponse:
    response.headers["Cache-Control"] = "no-store"
    return await asyncio.to_thread(get_nfl_odds_lines, date, away, home)


@router.get("/nfl/props/board", response_model=NbaPropBoardResponse)
async def nfl_props_board(
    response: Response,
    book: str | None = Query(default=None),
) -> NbaPropBoardResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_nfl_prop_board(book)
    except UnknownBoardBookError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"unknown book: {exc}",
            headers=_NO_STORE,
        ) from exc


@router.get("/nfl/games/{espn_event_id}", response_model=NflGameDetail)
async def nfl_game_detail(
    espn_event_id: str, response: Response
) -> NflGameDetail:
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
        logger.warning("NFL game detail unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NFL game is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get(
    "/nfl/games/{espn_event_id}/kalshi-prediction",
    response_model=NflKalshiPrediction,
)
async def nfl_kalshi_prediction(
    espn_event_id: str, response: Response
) -> NflKalshiPrediction:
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
        logger.warning("NFL Kalshi prediction unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NFL game is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get(
    "/nfl/games/{espn_event_id}/team-preview",
    response_model=NflTeamPreviewResponse,
)
async def nfl_team_preview(
    espn_event_id: str,
    response: Response,
    side: Literal["away", "home"] = Query(...),
) -> NflTeamPreviewResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_nfl_team_preview(espn_event_id, side)
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail="Game not found",
            headers=_NO_STORE,
        ) from exc
    except Exception as exc:
        logger.warning("NFL team preview unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NFL team preview is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get("/nfl/players/{player_slug}/profile", response_model=NflPlayerProfileResponse)
async def nfl_player_profile(
    player_slug: str, response: Response
) -> NflPlayerProfileResponse:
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


@router.get("/nfl/scoreboard/dates", response_model=NflScoreboardDatesResponse)
async def nfl_scoreboard_dates(response: Response) -> NflScoreboardDatesResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await nfl_scoreboard.get_scoreboard_dates()
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("NFL scoreboard dates unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NFL scoreboard is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get("/nfl/scoreboard/today", response_model=NflScoreboardResponse)
async def nfl_scoreboard_today(response: Response) -> NflScoreboardResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_today_scoreboard()
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("NFL scoreboard unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NFL scoreboard is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get("/nfl/scoreboard", response_model=NflScoreboardResponse)
async def nfl_scoreboard_by_date(
    response: Response,
    date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> NflScoreboardResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_scoreboard_for_date(date)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("NFL scoreboard unavailable for %s: %s", date, exc)
        raise HTTPException(
            status_code=502,
            detail="NFL scoreboard is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc
