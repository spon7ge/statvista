from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import CORS_ORIGINS, SIMULATION_ENGINE
from app.core.errors import register_exception_handlers
from app.domains.nba.simulation.precompute import start_precompute_loop


@asynccontextmanager
async def lifespan(_app: FastAPI):
    start_precompute_loop()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="statvista API",
    version="0.3.0",
    description=(
        "statvista basketball and baseball data backend. Live pages read ESPN, "
        "stats.wnba.com, the MLB Stats API, RotoWire, and Postgres odds snapshots. "
        "Scoreboard, game detail, odds, and prop-board routes are the public surface."
    ),
)

register_exception_handlers(app)

# Touch the setting so an unknown engine name fails before the first request.
_ = SIMULATION_ENGINE

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")
