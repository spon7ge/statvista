from __future__ import annotations

import asyncio
import logging
import time
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response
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
from app.domains.nba.simulation.assemble import (
    build_run_setup,
    lineup_changed,
    load_setup_payload,
    out_keys,
    quotes_for_book,
    resolve_score_mode,
)
from app.domains.nba.simulation.lineups import (
    lineup_is_usable,
    lineup_signature,
    saved_lineup,
    signature_from_lineup,
)
from app.domains.nba.simulation.precompute import listed_event_ids, listed_games
from app.domains.nba.simulation.store import pregame_result, saved_result
from app.domains.nba.simulation.engine import GameSetup, SimulationEngine
from app.domains.nba.simulation.freshness import apply_data_freshness
from app.domains.nba.simulation.bets import price_bets
from app.core.config import SIMULATION_CUSTOM_RUNS, SIMULATION_GAME_BETS
from app.domains.nba.simulation.schemas import (
    SimulationBetsResponse,
    SimulationGameResponse,
    SimulationGamesResponse,
    SimulationRunRequest,
    SimulationRunResponse,
    SimulationSetupResponse,
)
from app.domains.nba.simulation.service import (
    DEFAULT_RUNS,
    SimulationError,
    engine_info,
    cached_for_event,
    cached_run,
    game_box,
    get_run,
    load_engine,
    run_simulation,
    visitor_engine,
    visitor_engine_info,
)
from app.domains.nba.simulation.slots import SIM_SLOTS as _SIM_SLOTS
from app.domains.nba.simulation.nba_v1 import UNAVAILABLE
from app.domains.nba.team_preview import get_nba_team_preview

logger = logging.getLogger(__name__)

router = APIRouter(tags=["nba"])

_NO_STORE = {"Cache-Control": "no-store"}
_SIM_INFLIGHT: dict[str, asyncio.Future] = {}
_SIM_CUSTOM: dict[str, list[float]] = {}
_SIM_CUSTOM_LIMIT = 8
_SIM_CUSTOM_WINDOW = 60.0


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


def _sim_http(exc: SimulationError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail, headers=_NO_STORE)


_TRUSTED_PROXY_HOSTS = {"127.0.0.1", "::1", "testclient", "localhost"}


def _client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded and _trusted_proxy(peer):
        return forwarded.split(",")[0].strip() or peer
    return peer


def _trusted_proxy(peer: str) -> bool:
    if peer in _TRUSTED_PROXY_HOSTS:
        return True
    if peer.startswith("10.") or peer.startswith("192.168."):
        return True
    if peer.startswith("172."):
        try:
            second = int(peer.split(".")[1])
        except (IndexError, ValueError):
            return False
        return 16 <= second <= 31
    return False


def _limit_custom(ip: str) -> None:
    now = time.monotonic()
    recent = [stamp for stamp in _SIM_CUSTOM.get(ip, []) if now - stamp < _SIM_CUSTOM_WINDOW]
    if len(recent) >= _SIM_CUSTOM_LIMIT:
        raise HTTPException(status_code=429, detail="Too many custom runs", headers=_NO_STORE)
    recent.append(now)
    _SIM_CUSTOM[ip] = recent


def _require_listed(espn_event_id: str) -> None:
    if espn_event_id not in listed_event_ids():
        raise HTTPException(
            status_code=404,
            detail="This game isn't available yet.",
            headers=_NO_STORE,
        )


def _listed_game(espn_event_id: str) -> dict | None:
    for game in listed_games().get("games") or []:
        if str(game.get("espn_event_id") or game.get("id") or "") == espn_event_id:
            return game
    return None


def _game_tip(espn_event_id: str, saved: dict | None) -> str | None:
    listed = _listed_game(espn_event_id)
    tip = None if listed is None else listed.get("start_time_et")
    if not tip and saved is not None:
        tip = (saved.get("payload") or {}).get("start_time_et")
    return tip


def _frozen_after_tip(espn_event_id: str, saved: dict | None) -> bool:
    listed = _listed_game(espn_event_id)
    status = None if listed is None else listed.get("status")
    return bool(status) and status != "scheduled"


def _is_updating(espn_event_id: str, saved: dict | None) -> bool:
    if saved is None:
        return False
    if _frozen_after_tip(espn_event_id, saved):
        return False
    lineup = saved_lineup(espn_event_id)
    if not lineup_is_usable(lineup):
        return False
    current = signature_from_lineup(lineup, saved.get("payload") or {}, espn_event_id)
    return current is not None and current != saved.get("signature")


def _overlay_saved_minutes(payload: dict, saved: dict | None) -> dict:
    if not saved:
        return payload
    minutes = saved.get("default_minutes") or {}
    if not minutes:
        return payload
    packed = dict(payload)

    def apply(rows):
        updated = []
        for row in rows or []:
            item = dict(row)
            if item.get("key") in minutes:
                item["default_minutes"] = minutes[item["key"]]
                if "minutes" in item:
                    item["minutes"] = minutes[item["key"]]
            updated.append(item)
        return updated

    for side in ("away", "home"):
        if side not in packed:
            continue
        team = dict(packed[side])
        team["players"] = apply(team.get("players") or [])
        packed[side] = team
        private = f"_{side}_rows"
        if private in packed:
            packed[private] = apply(packed[private])
    return packed


@router.get(
    "/nba/simulations/games",
    response_model=SimulationGamesResponse,
)
async def nba_simulation_games(response: Response) -> SimulationGamesResponse:
    response.headers["Cache-Control"] = "no-store"
    packed = listed_games()
    return SimulationGamesResponse.model_validate(packed)


@router.get(
    "/nba/simulations/{espn_event_id}/setup",
    response_model=SimulationSetupResponse,
)
async def nba_simulation_setup(
    espn_event_id: str, response: Response
) -> SimulationSetupResponse:
    response.headers["Cache-Control"] = "no-store"
    if not is_valid_espn_event_id(espn_event_id):
        raise HTTPException(status_code=404, detail="Game not found", headers=_NO_STORE)
    _require_listed(espn_event_id)
    saved = saved_result(espn_event_id)
    try:
        payload = await load_setup_payload(
            espn_event_id, saved_lineup(espn_event_id), contact_engine=False
        )
    except SimulationError as exc:
        if exc.status_code == 409 and saved is not None and saved.get("payload"):
            payload = dict(saved["payload"])
        elif exc.status_code == 409:
            try:
                payload = await load_setup_payload(
                    espn_event_id,
                    saved_lineup(espn_event_id),
                    contact_engine=False,
                    allow_started=True,
                )
            except SimulationError as started_exc:
                raise _sim_http(started_exc) from started_exc
        else:
            raise _sim_http(exc) from exc
    listed = _listed_game(espn_event_id)
    if listed is not None and listed.get("status"):
        payload["status"] = listed["status"]
    current = payload.get("_matched_lineup")
    if (
        saved is not None
        and current is not None
        and lineup_signature(current) == saved.get("signature")
    ):
        payload = _overlay_saved_minutes(payload, saved)
    payload["engine"] = visitor_engine_info()
    return SimulationSetupResponse.model_validate(
        {key: payload[key] for key in SimulationSetupResponse.model_fields}
    )


@router.post(
    "/nba/simulations/{espn_event_id}",
    response_model=SimulationRunResponse,
)
async def nba_simulation_run(
    espn_event_id: str,
    body: SimulationRunRequest,
    request: Request,
    response: Response,
) -> SimulationRunResponse:
    response.headers["Cache-Control"] = "no-store"
    if not SIMULATION_CUSTOM_RUNS:
        raise HTTPException(
            status_code=403,
            detail="Custom simulation runs are turned off",
            headers=_NO_STORE,
        )
    if not is_valid_espn_event_id(espn_event_id):
        raise HTTPException(status_code=404, detail="Game not found", headers=_NO_STORE)
    engine = load_engine()
    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Simulations are coming soon",
            headers=_NO_STORE,
        )
    score = None if body.score is None else body.score.model_dump()
    try:
        score_mode = resolve_score_mode(engine, body.score_mode, score)
    except SimulationError as exc:
        raise _sim_http(exc) from exc
    default_mode = "vegas" if getattr(engine, "uses_market_lines", False) else "model"
    custom = bool(body.minutes) or bool(body.starters) or score_mode != default_mode
    if custom:
        _limit_custom(_client_ip(request))
    try:
        setup, payload = await build_run_setup(
            espn_event_id,
            body.minutes,
            score,
            score_mode,
            body.starters,
        )
    except SimulationError as exc:
        raise _sim_http(exc) from exc
    if score_mode == "vegas" and (
        payload.get("market_margin") is None or payload.get("market_total") is None
    ):
        raise HTTPException(
            status_code=422,
            detail="Odds for this game aren't out yet. Set a score to run it now.",
            headers=_NO_STORE,
        )
    if setup.score_target is not None and not engine.supports_score_target:
        raise HTTPException(
            status_code=422,
            detail="This engine cannot use a score target",
            headers=_NO_STORE,
        )
    inflight_key = (
        f"{espn_event_id}:{sorted(body.minutes.items())}:{body.score}:"
        f"{payload.get('market_margin')}:{payload.get('market_total')}:"
        f"{score_mode}:{body.starters}"
    )
    run_count = int(getattr(engine, "default_runs", DEFAULT_RUNS))
    # A finished run needs no slot, so it is served even when both are busy.
    summary = cached_run(
        setup, engine=engine, runs=run_count, lineup_token=payload["_lineup_token"]
    )
    existing = _SIM_INFLIGHT.get(inflight_key)
    if summary is not None:
        pass
    elif existing is not None:
        summary = await existing
    else:
        loop = asyncio.get_running_loop()
        future: asyncio.Future = loop.create_future()
        _SIM_INFLIGHT[inflight_key] = future
        try:
            try:
                await asyncio.wait_for(_SIM_SLOTS.acquire(), timeout=20.0)
            except TimeoutError as exc:
                busy = HTTPException(
                    status_code=429, detail="Simulation is busy", headers=_NO_STORE
                )
                future.set_exception(busy)
                future.exception()
                raise busy from exc
            try:
                summary = await asyncio.to_thread(
                    run_simulation,
                    setup,
                    engine=engine,
                    runs=run_count,
                    lineup_token=payload["_lineup_token"],
                )
            except SimulationError as exc:
                http = _sim_http(exc)
                future.set_exception(http)
                future.exception()
                raise http from exc
            finally:
                _SIM_SLOTS.release()
            future.set_result(summary)
        except HTTPException:
            raise
        except Exception as exc:
            if not future.done():
                future.set_exception(exc)
            raise
        finally:
            _SIM_INFLIGHT.pop(inflight_key, None)
    return await _run_response(summary, setup, payload, engine, body.minutes)


@router.get(
    "/nba/simulations/{espn_event_id}/ready",
    response_model=SimulationRunResponse | None,
)
async def nba_simulation_ready(
    espn_event_id: str, response: Response
) -> SimulationRunResponse | None:
    """The finished default run for a game, or null. Never starts a simulation."""
    response.headers["Cache-Control"] = "no-store"
    if not is_valid_espn_event_id(espn_event_id):
        raise HTTPException(status_code=404, detail="Game not found", headers=_NO_STORE)
    from app.domains.nba.simulation import service as simulation_service

    if simulation_service.SIMULATION_ENGINE == "off":
        return None
    _require_listed(espn_event_id)
    saved_any = saved_result(espn_event_id)
    tip = _game_tip(espn_event_id, saved_any)
    listed = _listed_game(espn_event_id)
    listed_status = None if listed is None else listed.get("status")
    if saved_any is not None:
        saved = pregame_result(espn_event_id, tip, status=listed_status)
        if saved is None:
            return None
    else:
        saved = None
    stored = saved if saved is not None else cached_for_event(espn_event_id)
    if stored is None:
        return None
    payload = dict(stored.get("payload") or {})
    payload.setdefault("market_margin", stored["setup"].market_margin)
    payload.setdefault("market_total", stored["setup"].market_total)
    payload.setdefault("_odds", {"as_of": None})
    payload.setdefault(
        "_away_rows", (payload.get("away") or {}).get("players") or []
    )
    payload.setdefault(
        "_home_rows", (payload.get("home") or {}).get("players") or []
    )
    response_body = await _run_response(
        stored["summary"], stored["setup"], payload, stored["engine"], {}
    )
    packed = response_body.model_dump()
    packed["updating"] = _is_updating(espn_event_id, saved)
    listed = _listed_game(espn_event_id)
    if listed is not None and listed.get("status") == "final":
        packed["actual_away_score"] = listed.get("away_score")
        packed["actual_home_score"] = listed.get("home_score")
        packed["close_margin"] = listed.get("close_margin")
        packed["close_total"] = listed.get("close_total")
    return SimulationRunResponse.model_validate(packed)


async def _run_response(
    summary: dict,
    setup: GameSetup,
    payload: dict,
    engine: SimulationEngine,
    minutes: dict[str, float],
) -> SimulationRunResponse:
    market_margin = payload.get("market_margin")
    market_total = payload.get("market_total")
    stored = get_run(summary["run_id"])
    scores = stored["result"].team_score
    cover = None
    over = None
    mode = setup.score_mode or (
        "vegas" if getattr(engine, "uses_market_lines", False) else "model"
    )
    hide_market = (
        bool(getattr(engine, "uses_market_lines", False)) and mode == "vegas"
    ) or setup.score_target is not None
    if SIMULATION_GAME_BETS and market_margin is not None and not hide_market:
        cover = float(((scores[:, 1] - scores[:, 0]) > market_margin).mean())
    if SIMULATION_GAME_BETS and market_total is not None and not hide_market:
        over = float((scores.sum(axis=1) > market_total).mean())
    info = await apply_data_freshness(visitor_engine_info())
    packed = {
        **summary,
        "engine": info,
        "cover_pct": cover,
        "over_pct": over,
        "market_margin": market_margin,
        "market_total": market_total,
        "lineup_changed": lineup_changed(payload, minutes, setup),
        "odds_as_of": payload["_odds"].get("as_of"),
        "data_stale": info.get("data_stale", False),
        "score_mode": mode,
    }
    return SimulationRunResponse.model_validate(packed)


@router.get(
    "/nba/simulations/runs/{run_id}/bets",
    response_model=SimulationBetsResponse,
)
async def nba_simulation_bets(
    run_id: str,
    response: Response,
    book: str = Query(..., min_length=2, max_length=32),
) -> SimulationBetsResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        stored = get_run(run_id)
    except SimulationError as exc:
        raise _sim_http(exc) from exc
    setup = stored["setup"]
    saved = saved_result(setup.event_id)
    updating = False
    if saved is not None and saved["summary"]["run_id"] == run_id:
        updating = _is_updating(setup.event_id, saved)
        if updating:
            return SimulationBetsResponse(
                run_id=run_id,
                book=book,
                updating=True,
                bets=[],
            )
    try:
        payload = await load_setup_payload(
            setup.event_id, saved_lineup(setup.event_id), contact_engine=False
        )
        if (
            saved is not None
            and payload.get("_matched_lineup") is not None
            and lineup_signature(payload["_matched_lineup"]) == saved.get("signature")
        ):
            payload = _overlay_saved_minutes(payload, saved)
        packed = await quotes_for_book(
            payload,
            book,
            score_targeted=setup.score_target is not None,
        )
    except SimulationError as exc:
        if exc.status_code == 409 and saved is not None and saved.get("payload"):
            payload = dict(saved["payload"])
            payload.setdefault("_odds", {"as_of": None})
            payload.setdefault(
                "_away_rows", (payload.get("away") or {}).get("players") or []
            )
            payload.setdefault(
                "_home_rows", (payload.get("home") or {}).get("players") or []
            )
            try:
                packed = await quotes_for_book(
                    payload,
                    book,
                    score_targeted=setup.score_target is not None,
                )
            except SimulationError as fallback_exc:
                raise _sim_http(fallback_exc) from fallback_exc
        else:
            raise _sim_http(exc) from exc
    if packed["stale"]:
        return SimulationBetsResponse(
            run_id=run_id,
            book=book,
            as_of=packed.get("odds_as_of"),
            stale=True,
            stale_message=f"{book} odds are out of date",
            bets=[],
        )
    rows = price_bets(
        stored["result"],
        packed["quotes"],
        books_same_line=packed["books_same_line"],
        out_keys=out_keys(setup),
        engine_stats=stored["engine"].stats,
        score_targeted=setup.score_target is not None,
        stale_books=packed["stale_books"],
        home_abbrev=setup.home_abbrev,
        away_abbrev=setup.away_abbrev,
        uses_market_lines=bool(getattr(stored["engine"], "uses_market_lines", False))
        and (
            (setup.score_mode or ("vegas" if getattr(stored["engine"], "uses_market_lines", False) else "model"))
            == "vegas"
        ),
    )
    return SimulationBetsResponse(
        run_id=run_id,
        book=book,
        as_of=packed.get("odds_as_of"),
        props_unavailable=packed["props_unavailable"],
        props_message=(
            "Player props for this game aren't available yet."
            if packed["props_unavailable"]
            else None
        ),
        lineup_changed=lineup_changed(
            payload, stored["summary"]["setup"]["minutes"], setup
        ),
        score_targeted=setup.score_target is not None,
        updating=updating,
        bets=rows,
    )


@router.get(
    "/nba/simulations/runs/{run_id}/games/{n}",
    response_model=SimulationGameResponse,
)
async def nba_simulation_game(
    run_id: str, n: int, response: Response
) -> SimulationGameResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return SimulationGameResponse.model_validate(game_box(run_id, n))
    except SimulationError as exc:
        raise _sim_http(exc) from exc

