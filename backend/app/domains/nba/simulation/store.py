"""One saved simulation result per game, kept on disk across restarts."""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

from app.core.config import REPO_ROOT
from app.domains.nba.simulation.engine import GameSetup, PlayerSetup, ScoreTarget, SimulationRuns

logger = logging.getLogger(__name__)
ET = ZoneInfo("America/New_York")
STORE_DIR = REPO_ROOT / "data" / "cache" / "simulations"
KEEP_DAYS = 2

_results: dict[str, dict[str, Any]] = {}
_by_run: dict[str, str] = {}


def store_dir() -> Path:
    return STORE_DIR


def set_store_dir(path: Path) -> None:
    global STORE_DIR
    STORE_DIR = path


def clear_saved_results() -> None:
    _results.clear()
    _by_run.clear()


def saved_result(event_id: str) -> dict[str, Any] | None:
    return _results.get(event_id)


def _parse_tip(tip: str | None) -> datetime | None:
    if not tip:
        return None
    text = str(tip).strip().replace("Z", "+00:00")
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=ET)
    return stamp


def _saved_before_start(saved: dict[str, Any], tip: str | None) -> bool:
    status_at_save = saved.get("status_at_save")
    if status_at_save == "scheduled":
        return True
    if status_at_save:
        return False
    finished = _parse_tip(str(saved.get("finished_at") or ""))
    start = _parse_tip(tip)
    return finished is not None and start is not None and finished < start


def pregame_result(
    event_id: str, tip: str | None = None, *, status: str | None = None
) -> dict[str, Any] | None:
    saved = saved_result(event_id)
    if saved is None:
        return None
    # A delayed game stays scheduled after the original tip, so the latest
    # pre-start save is still the prediction until the game actually starts.
    if status == "scheduled":
        return saved
    if _saved_before_start(saved, tip):
        return saved
    return None


def saved_by_run(run_id: str) -> dict[str, Any] | None:
    event_id = _by_run.get(run_id)
    if event_id is None:
        return None
    return _results.get(event_id)


def all_saved() -> dict[str, dict[str, Any]]:
    return dict(_results)


def _json_path(event_id: str) -> Path:
    return store_dir() / f"{event_id}.json"


def _npz_path(event_id: str) -> Path:
    return store_dir() / f"{event_id}.npz"


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_bytes(data)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _atomic_write_text(path: Path, text: str) -> None:
    _atomic_write_bytes(path, text.encode())


def _setup_to_json(setup: GameSetup) -> dict[str, Any]:
    return {
        "event_id": setup.event_id,
        "away_abbrev": setup.away_abbrev,
        "home_abbrev": setup.home_abbrev,
        "game_date": setup.game_date,
        "market_margin": setup.market_margin,
        "market_total": setup.market_total,
        "locked_minutes": dict(setup.locked_minutes),
        "score_mode": setup.score_mode,
        "score_target": None
        if setup.score_target is None
        else {
            "home_margin": setup.score_target.home_margin,
            "total": setup.score_target.total,
        },
        "players": [
            {
                "key": player.key,
                "name": player.name,
                "position": player.position,
                "starter": player.starter,
                "minutes": player.minutes,
                "team": player.team,
                "season_minutes": player.season_minutes,
                "season": dict(player.season),
                "out": player.out,
                "gtd": player.gtd,
                "injury_status": player.injury_status,
            }
            for player in setup.players
        ],
    }


def _setup_from_json(payload: dict[str, Any]) -> GameSetup:
    target = payload.get("score_target")
    return GameSetup(
        event_id=payload["event_id"],
        away_abbrev=payload["away_abbrev"],
        home_abbrev=payload["home_abbrev"],
        players=tuple(
            PlayerSetup(
                key=row["key"],
                name=row["name"],
                position=row.get("position"),
                starter=bool(row.get("starter")),
                minutes=float(row.get("minutes") or 0),
                team=row["team"],
                season_minutes=float(row.get("season_minutes") or 1),
                season=dict(row.get("season") or {}),
                out=bool(row.get("out")),
                gtd=bool(row.get("gtd")),
                injury_status=row.get("injury_status"),
            )
            for row in payload.get("players") or []
        ),
        score_target=None
        if not target
        else ScoreTarget(
            home_margin=float(target["home_margin"]), total=float(target["total"])
        ),
        game_date=payload.get("game_date"),
        market_margin=payload.get("market_margin"),
        market_total=payload.get("market_total"),
        locked_minutes=dict(payload.get("locked_minutes") or {}),
        score_mode=payload.get("score_mode"),
    )


def save_result(
    event_id: str,
    *,
    signature: dict[str, Any],
    slate_date: str,
    setup: GameSetup,
    engine: Any,
    result: SimulationRuns,
    summary: dict[str, Any],
    payload: dict[str, Any],
    game_status: str | None = None,
) -> None:
    """Replace the saved result only after the new run is complete."""
    finished_at = datetime.now(ET).isoformat()
    existing = _results.get(event_id)
    tip = payload.get("start_time_et")
    if not tip and existing is not None:
        tip = (existing.get("payload") or {}).get("start_time_et")
    # Stamp only a current status read. Payload status is captured at run start
    # and can still say scheduled after tip.
    status_at_save = game_status
    if existing is not None:
        kept_before_start = _saved_before_start(existing, str(tip) if tip else None)
        started = bool(status_at_save) and status_at_save != "scheduled"
        new_finished = _parse_tip(finished_at)
        start = _parse_tip(str(tip) if tip else None)
        crossed_tip = (
            new_finished is not None and start is not None and new_finished >= start
        )
        if kept_before_start and (started or (status_at_save is None and crossed_tip)):
            # A run that finished after the game started must not erase the last pre-start save.
            return
    meta = {
        "event_id": event_id,
        "run_id": summary["run_id"],
        "signature": signature,
        "slate_date": slate_date,
        "finished_at": finished_at,
        "status_at_save": status_at_save,
        "setup": _setup_to_json(setup),
        "summary": summary,
        "default_minutes": {
            player.key: player.minutes for player in setup.players
        },
        "payload": {
            key: payload[key]
            for key in (
                "espn_event_id",
                "status",
                "start_time_et",
                "game_date",
                "away",
                "home",
                "market_margin",
                "market_total",
                "books",
                "engine",
            )
            if key in payload
        },
        "engine": {
            "name": getattr(engine, "name", None),
            "version": getattr(engine, "version", None),
            "stats": list(getattr(engine, "stats", ()) or ()),
            "is_placeholder": bool(getattr(engine, "is_placeholder", False)),
            "supports_score_target": bool(getattr(engine, "supports_score_target", False)),
            "uses_market_lines": bool(getattr(engine, "uses_market_lines", False)),
        },
        "player_keys": list(result.player_keys),
        "stats": list(result.stats),
        "data_date": result.data_date,
        "unmatched": list(result.unmatched),
    }
    npz_tmp = _npz_path(event_id).with_name(f"{event_id}.npz.{os.getpid()}.tmp")
    store_dir().mkdir(parents=True, exist_ok=True)
    arrays = {
        "team_score": np.asarray(result.team_score),
        "player_stats": np.asarray(result.player_stats),
    }
    if result.player_minutes is not None:
        arrays["player_minutes"] = np.asarray(result.player_minutes)
    try:
        with npz_tmp.open("wb") as handle:
            np.savez(handle, **arrays)
        npz_tmp.replace(_npz_path(event_id))
    finally:
        npz_tmp.unlink(missing_ok=True)
    _atomic_write_text(_json_path(event_id), json.dumps(meta))
    _remember(event_id, meta, setup, engine, result, summary, payload)


def _remember(event_id, meta, setup, engine, result, summary, payload) -> None:
    old = _results.get(event_id)
    if old is not None:
        _by_run.pop(old["summary"]["run_id"], None)
    stored = {
        "key": f"saved:{event_id}",
        "setup": setup,
        "engine": engine,
        "result": result,
        "summary": summary,
        "signature": meta["signature"],
        "slate_date": meta["slate_date"],
        "finished_at": meta["finished_at"],
        "status_at_save": meta.get("status_at_save"),
        "default_minutes": meta.get("default_minutes") or {},
        "payload": payload,
        "created": time.monotonic(),
        "touched": time.monotonic(),
    }
    _results[event_id] = stored
    _by_run[summary["run_id"]] = event_id


def _load_one(json_path: Path) -> None:
    meta = json.loads(json_path.read_text())
    event_id = str(meta["event_id"])
    packed = np.load(_npz_path(event_id), allow_pickle=False)
    minutes = packed["player_minutes"] if "player_minutes" in packed.files else None
    result = SimulationRuns(
        team_score=np.asarray(packed["team_score"]),
        player_stats=np.asarray(packed["player_stats"]),
        player_keys=tuple(meta.get("player_keys") or ()),
        stats=tuple(meta.get("stats") or ()),
        player_minutes=None if minutes is None else np.asarray(minutes),
        data_date=meta.get("data_date"),
        unmatched=tuple(meta.get("unmatched") or ()),
    )
    setup = _setup_from_json(meta["setup"])
    engine_meta = meta.get("engine") or {}
    engine = type(
        "SavedEngine",
        (),
        {
            "name": engine_meta.get("name") or "saved",
            "version": engine_meta.get("version") or "saved",
            "stats": tuple(engine_meta.get("stats") or ()),
            "is_placeholder": bool(engine_meta.get("is_placeholder")),
            "supports_score_target": bool(engine_meta.get("supports_score_target")),
            "uses_market_lines": bool(engine_meta.get("uses_market_lines")),
            "data_date": meta.get("data_date"),
            "data_stale": False,
        },
    )()
    payload = dict(meta.get("payload") or {})
    payload["_away_rows"] = (payload.get("away") or {}).get("players") or []
    payload["_home_rows"] = (payload.get("home") or {}).get("players") or []
    payload["_odds"] = {"as_of": None, "by_book": {}}
    payload["_lineup_token"] = ""
    _remember(event_id, meta, setup, engine, result, meta["summary"], payload)


def load_saved_results(*, today: str | None = None) -> None:
    """Load today's results and delete files more than two days old."""
    directory = store_dir()
    if not directory.is_dir():
        return
    cutoff = datetime.now(ET).date() - timedelta(days=KEEP_DAYS)
    day = today or datetime.now(ET).date().isoformat()
    for json_path in directory.glob("*.json"):
        try:
            meta = json.loads(json_path.read_text())
            slate = str(meta.get("slate_date") or "")
            finished = str(meta.get("finished_at") or "")[:10]
            stamp = slate or finished
            if stamp and stamp < cutoff.isoformat():
                json_path.unlink(missing_ok=True)
                _npz_path(str(meta.get("event_id") or json_path.stem)).unlink(
                    missing_ok=True
                )
                continue
            yesterday = (datetime.fromisoformat(day).date() - timedelta(days=1)).isoformat()
            if slate and slate not in {day, yesterday}:
                continue
            _load_one(json_path)
        except Exception:
            logger.warning("could not load saved simulation %s", json_path.name, exc_info=True)


def drop_old_files() -> None:
    load_saved_results()
