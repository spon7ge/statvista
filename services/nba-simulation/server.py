"""HTTP front for the NBA simulation engine. The site API never imports this."""

from __future__ import annotations

import io
import logging
from contextlib import asynccontextmanager
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from runtime import expected_minutes, health_payload, load_state, simulate_game

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        load_state()
    except Exception:
        logger.exception("simulation models or data failed to load at startup")
    yield


app = FastAPI(title="nba-simulation", lifespan=lifespan)


class ScoreTargetIn(BaseModel):
    home_margin: float
    total: float


class PlayerIn(BaseModel):
    key: str
    name: str
    team: str
    starter: bool = False
    gtd: bool = False
    injury_status: str | None = None
    out: bool = False
    position: str | None = None


class SimulateIn(BaseModel):
    game_date: str
    home: str
    away: str
    market_margin: float | None = None
    market_total: float | None = None
    score_target: ScoreTargetIn | None = None
    runs: int = Field(default=2000, ge=1, le=20_000)
    seed: int = 42
    players: list[PlayerIn]
    locked_minutes: dict[str, float] = Field(default_factory=dict)


@app.get("/health")
def health() -> JSONResponse:
    payload = health_payload()
    status = 200 if payload.get("ok") else 503
    return JSONResponse(payload, status_code=status)


@app.post("/minutes")
def minutes(body: SimulateIn) -> dict[str, Any]:
    try:
        return expected_minutes(body.model_dump())
    except Exception as exc:
        logger.exception("minutes projection failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/simulate")
def simulate(body: SimulateIn) -> Response:
    try:
        result = simulate_game(body.model_dump())
    except Exception as exc:
        logger.exception("simulation failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    buffer = io.BytesIO()
    np.savez_compressed(
        buffer,
        team_score=result["team_score"],
        player_stats=result["player_stats"],
        player_minutes=result["player_minutes"],
        player_keys=result["player_keys"],
        stats=result["stats"],
        data_date=result["data_date"],
        unmatched=result["unmatched"],
        version=result["version"],
    )
    return Response(content=buffer.getvalue(), media_type="application/octet-stream")
