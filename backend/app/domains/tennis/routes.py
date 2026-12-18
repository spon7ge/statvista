from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Response

from app.domains.nba.schemas_prop_board import NbaPropBoardResponse
from app.domains.tennis.prop_board import UnknownBoardBookError, get_tennis_prop_board

router = APIRouter(tags=["tennis"])

_NO_STORE = {"Cache-Control": "no-store"}


@router.get("/tennis/props/board", response_model=NbaPropBoardResponse)
async def tennis_props_board(
    response: Response,
    book: str | None = Query(default=None),
) -> NbaPropBoardResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_tennis_prop_board(book)
    except UnknownBoardBookError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"unknown book: {exc}",
            headers=_NO_STORE,
        ) from exc
