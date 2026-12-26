"""Default nba_v1 runs for today's remaining games, one at a time."""

from __future__ import annotations

import asyncio
import logging

from app.core.config import SIMULATION_ENGINE
from app.domains.nba.scoreboard import get_today_scoreboard
from app.domains.nba.simulation.assemble import build_run_setup
from app.domains.nba.simulation.service import load_engine, run_simulation
from app.domains.nba.simulation.slots import SIM_SLOTS

logger = logging.getLogger(__name__)

_task: asyncio.Task | None = None


async def precompute_today() -> None:
    if SIMULATION_ENGINE != "nba_v1":
        return
    engine = load_engine()
    if engine is None:
        return
    try:
        board = await get_today_scoreboard()
    except Exception:
        logger.warning("precompute could not load today's scoreboard", exc_info=True)
        return
    for game in board.games:
        if game.status != "scheduled":
            continue
        event_id = game.espn_event_id or game.id
        try:
            setup, payload = await build_run_setup(event_id, {}, None)
            if setup.market_margin is None or setup.market_total is None:
                continue
            try:
                await asyncio.wait_for(SIM_SLOTS.acquire(), timeout=60.0)
            except TimeoutError:
                logger.info("precompute skipped %s; user runs hold the slots", event_id)
                continue
            try:
                await asyncio.to_thread(
                    run_simulation,
                    setup,
                    engine=engine,
                    runs=int(getattr(engine, "default_runs", 2000)),
                    lineup_token=payload["_lineup_token"],
                )
            finally:
                SIM_SLOTS.release()
        except Exception:
            logger.warning("precompute skipped %s", event_id, exc_info=True)


def start_precompute_loop() -> None:
    global _task
    if SIMULATION_ENGINE != "nba_v1":
        return
    if _task is not None and not _task.done():
        return

    async def loop() -> None:
        while True:
            await precompute_today()
            await asyncio.sleep(15 * 60)

    _task = asyncio.create_task(loop())
