"""Default My-model runs for today's RotoWire slate, one game at a time."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.core.config import SIMULATION_ENGINE
from app.domains.nba.scoreboard import current_nba_game_status, get_scoreboard_for_date
from app.domains.nba.simulation.assemble import build_run_setup, load_setup_payload
from app.domains.nba.simulation.closing import closing_market
from app.domains.nba.simulation.freshness import last_completed_nba_date
from app.domains.nba.simulation.lineups import (
    calendar_et_date,
    lineup_is_usable,
    lineup_signature,
    previous_et_date,
    save_usable_lineup,
    saved_lineup,
)
from app.domains.nba.simulation.service import (
    load_engine,
    refresh_engine_health,
    run_simulation,
    visitor_engine_info,
)
from app.domains.nba.simulation.slots import SIM_SLOTS
from app.domains.nba.simulation.store import pregame_result, save_result, saved_result
from app.providers.rotowire.nba_lineups import get_rotowire_game_lineup, get_rotowire_slate

logger = logging.getLogger(__name__)
ET = ZoneInfo("America/New_York")
CHECK_SECONDS = 5 * 60
FIRST_RUN_DEADLINE_HOUR = 9

_task: asyncio.Task | None = None
_listed: dict[str, Any] = {"date": None, "games": []}


def listed_games() -> dict[str, Any]:
    return {"date": _listed.get("date"), "games": list(_listed.get("games") or [])}


def listed_event_ids() -> set[str]:
    return {
        str(game.get("espn_event_id") or game.get("id"))
        for game in (_listed.get("games") or [])
    }


def set_listed_games(date: str | None, games: list[dict[str, Any]]) -> None:
    _listed["date"] = date
    _listed["games"] = list(games)


def _tip_sort(game) -> str:
    return str(getattr(game, "start_time_et", "") or "")


def _game_card(game, slate_date: str) -> dict[str, Any]:
    event_id = game.espn_event_id or game.id
    card = {
        "id": event_id,
        "espn_event_id": event_id,
        "start_time_et": game.start_time_et,
        "game_date": slate_date,
        "status": game.status,
        "away": {
            "abbrev": game.away.abbrev,
            "name": game.away.name,
            "logo_url": game.away.logo_url,
        },
        "home": {
            "abbrev": game.home.abbrev,
            "name": game.home.name,
            "logo_url": game.home.logo_url,
        },
    }
    if game.status == "final":
        saved = pregame_result(event_id, game.start_time_et, status=game.status)
        close = closing_market(slate_date, game.away.abbrev, game.home.abbrev)
        card.update(
            {
                "away_score": game.away.score,
                "home_score": game.home.score,
                "model_away_score": None if saved is None else saved["summary"]["away_score"],
                "model_home_score": None if saved is None else saved["summary"]["home_score"],
                "close_margin": close["margin"],
                "close_total": close["total"],
                "pregame_saved": saved is not None,
            }
        )
    return card


async def _lineup_for_game(game) -> dict[str, Any] | None:
    return await get_rotowire_game_lineup(
        away_abbr=game.away.abbrev, home_abbr=game.home.abbrev
    )


async def _stats_ready(engine) -> bool:
    data_date = getattr(engine, "data_date", None)
    if not data_date:
        info = visitor_engine_info()
        data_date = info.get("data_date")
    if not data_date:
        return True
    last = await _last_finished_before_today()
    if last is None:
        return True
    if str(data_date) >= last:
        return True
    now = datetime.now(ET)
    if now.hour >= FIRST_RUN_DEADLINE_HOUR:
        logger.warning(
            "first simulation runs proceeding at 9:00 AM Eastern; data_date %s is behind %s",
            data_date,
            last,
        )
        return True
    return False


async def _last_finished_before_today() -> str | None:
    today = datetime.now(ET).date()
    for delta in range(1, 11):
        day = (today - timedelta(days=delta)).isoformat()
        try:
            board = await get_scoreboard_for_date(day)
        except Exception:
            logger.warning("could not load scoreboard for %s", day, exc_info=True)
            continue
        if any(game.status == "final" for game in board.games):
            return day
    last = await last_completed_nba_date()
    if last and last < today.isoformat():
        return last
    return None


def _change_reason(old: dict[str, Any] | None, new: dict[str, Any]) -> str:
    if not old:
        return "first run"
    changed: list[str] = []
    for side in ("away", "home"):
        before = old.get(side) or {}
        after = new.get(side) or {}
        for key in sorted(set(before.get("starters") or []) ^ set(after.get("starters") or [])):
            changed.append(key)
        for key in sorted(set(before.get("out") or []) ^ set(after.get("out") or [])):
            changed.append(key)
    return ", ".join(changed) if changed else "lineup"


_DAY_STATUSES = {"scheduled", "live", "halftime", "final"}


async def _refresh_listed(slate_date: str, board) -> list[Any]:
    listed = []
    games = [game for game in board.games if game.status in _DAY_STATUSES]
    games.sort(key=_tip_sort)
    today = slate_date
    for game in games:
        event_id = game.espn_event_id or game.id
        scraped = await _lineup_for_game(game)
        if lineup_is_usable(scraped, today=today) and scraped.get("slate_date") == slate_date:
            save_usable_lineup(event_id, scraped)
        if game.status != "scheduled":
            # Keep the pregame result on the slate after tip. Do not start a
            # new run once the game is live or final.
            if (
                saved_result(event_id) is not None
                or saved_lineup(event_id, today=today) is not None
            ):
                listed.append(game)
            continue
        kept = saved_lineup(event_id, today=today)
        if kept is None and saved_result(event_id) is None:
            continue
        if kept is None and saved_result(event_id) is not None:
            listed.append(game)
            continue
        if kept is not None:
            listed.append(game)
    set_listed_games(slate_date, [_game_card(game, slate_date) for game in listed])
    return listed


async def precompute_today() -> None:
    if SIMULATION_ENGINE not in {"nba_v1", "placeholder"}:
        return
    refresh_engine_health()
    engine = load_engine()
    if engine is None:
        return
    slate = await get_rotowire_slate()
    today = calendar_et_date()
    if not slate or not slate.get("slate_date"):
        logger.warning("precompute kept the last slate; RotoWire scrape was not usable")
        return
    slate_date = str(slate["slate_date"])
    if slate_date not in {today, previous_et_date(today)}:
        logger.info("precompute skipped; RotoWire slate %s is not today %s", slate_date, today)
        set_listed_games(slate_date, [])
        return
    if slate_date != today:
        logger.info(
            "keeping RotoWire slate %s after midnight; today is %s",
            slate_date,
            today,
        )
    try:
        board = await get_scoreboard_for_date(slate_date)
    except Exception:
        logger.warning("precompute could not load the RotoWire slate scoreboard", exc_info=True)
        return
    games = await _refresh_listed(slate_date, board)
    ready = await _stats_ready(engine)
    today = slate_date
    for game in games:
        event_id = game.espn_event_id or game.id
        if game.status != "scheduled":
            continue
        saved = saved_result(event_id)
        lineup = saved_lineup(event_id, today=today)
        if lineup is None:
            continue
        if not lineup_is_usable(lineup, today=today):
            continue
        try:
            payload = await load_setup_payload(
                event_id, lineup, contact_engine=True, allow_started=True
            )
        except Exception:
            logger.warning("precompute skipped %s", event_id, exc_info=True)
            continue
        matched = payload.get("_matched_lineup") or {}
        signature = lineup_signature(matched)
        if saved is None:
            if not ready:
                continue
            reason = "first run"
        elif saved.get("signature") != signature:
            reason = _change_reason(saved.get("signature"), signature)
        else:
            continue
        fresh = await _lineup_for_game(game)
        if lineup_is_usable(fresh, today=today):
            save_usable_lineup(event_id, fresh)
            lineup = fresh
        elif saved_lineup(event_id, today=today) is None:
            continue
        else:
            lineup = saved_lineup(event_id, today=today)
        started = time.monotonic()
        try:
            setup, payload = await build_run_setup(
                event_id, {}, None, "model", None, lineup=lineup, allow_started=True
            )
            matched = payload.get("_matched_lineup") or {}
            signature = lineup_signature(matched)
            try:
                await asyncio.wait_for(SIM_SLOTS.acquire(), timeout=60.0)
            except TimeoutError:
                logger.info("precompute skipped %s; user runs hold the slots", event_id)
                continue
            try:
                summary = await asyncio.to_thread(
                    run_simulation,
                    setup,
                    engine=engine,
                    runs=int(getattr(engine, "default_runs", 10_000)),
                    lineup_token=payload["_lineup_token"],
                )
            finally:
                SIM_SLOTS.release()
            from app.domains.nba.simulation.service import get_run

            stored = get_run(summary["run_id"])
            status_at_save = None
            try:
                status_at_save = await current_nba_game_status(slate_date, event_id)
            except Exception:
                logger.warning(
                    "could not read current status for %s before save",
                    event_id,
                    exc_info=True,
                )
                status_at_save = None
            save_result(
                event_id,
                signature=signature,
                slate_date=slate_date,
                setup=setup,
                engine=engine,
                result=stored["result"],
                summary=summary,
                payload=payload,
                game_status=status_at_save,
            )
            logger.info(
                "simulated %s (%s) in %.1fs",
                event_id,
                reason,
                time.monotonic() - started,
            )
        except Exception:
            logger.warning("precompute failed %s", event_id, exc_info=True)


def start_precompute_loop() -> None:
    global _task
    import os

    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    if SIMULATION_ENGINE not in {"nba_v1", "placeholder"}:
        return
    if _task is not None and not _task.done():
        return

    async def loop() -> None:
        while True:
            try:
                await precompute_today()
            except Exception:
                logger.warning("precompute loop failed", exc_info=True)
            await asyncio.sleep(CHECK_SECONDS)

    _task = asyncio.create_task(loop())
