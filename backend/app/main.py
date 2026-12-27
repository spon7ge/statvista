import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import CORS_ORIGINS, SIMULATION_ENGINE
from app.core.errors import register_exception_handlers
from app.domains.nba.simulation.precompute import start_precompute_loop
from app.domains.nba.simulation.service import refresh_engine_health
from app.domains.nba.simulation.store import load_saved_results


def _show_simulation_logs() -> None:
    sim_logger = logging.getLogger("app.domains.nba.simulation")
    if sim_logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    sim_logger.addHandler(handler)
    sim_logger.setLevel(logging.INFO)
    sim_logger.propagate = False


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _show_simulation_logs()
    load_saved_results()
    refresh_engine_health()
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
