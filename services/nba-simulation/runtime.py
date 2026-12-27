"""Load models and data once, then simulate from site inputs.

Web runs do not read lines.json or RotoWire. Offline scripts still can.
"""

from __future__ import annotations

import hashlib
import logging
import re
import threading
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent

from game_simulation_engine.assists.assists import Assists
from game_simulation_engine.data.loaders import load_playerlogs
from game_simulation_engine.data.loaders_helpers import (
    built_season_file,
    current_nba_season,
)
from game_simulation_engine.minutes.minute_features import build_live_features
from game_simulation_engine.minutes.minutes_distribution import MinutesDistribution
from game_simulation_engine.minutes.minutes_model import XGBoostMinutesModel
from game_simulation_engine.minutes.rotations import Rotations
from game_simulation_engine.minutes.rotations_helper import (
    load_built_stints,
    norm_name,
    scale_to_total,
)
from game_simulation_engine.possessions.possessions import Possessions
from game_simulation_engine.rebounds.rebounds import Rebounds
from game_simulation_engine.scoring.scoring import Scoring
from game_simulation_engine.simulations.simulation import SimulateGame
from game_simulation_engine.team_outcome.team_rating import expected_margin
from game_simulation_engine.usage.usage import Usage

logger = logging.getLogger(__name__)
PACIFIC = ZoneInfo("America/Los_Angeles")
CAPS_ERROR = "Not enough available players"
STATS = ("points", "rebounds", "assists", "threes")
_ENGINE_STATS = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "fg3m"}
_WS = re.compile(r"\s+")
_LOCK = threading.Lock()
_STATE: dict[str, Any] | None = None
_DATA_MTIME = 0.0


def match_player_key(name: str) -> str:
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return _WS.sub(" ", text.casefold().strip())


def _gamelog_path() -> Path:
    season = current_nba_season(datetime.now(PACIFIC).date())
    return ROOT / "data" / "silver" / "nba" / season / "regular_season" / "player_gamelogs.parquet"


def _pbp_paths() -> list[Path]:
    season = current_nba_season(datetime.now(PACIFIC).date())
    return [
        built_season_file(season, "events.parquet"),
        built_season_file(season, "stints.parquet"),
        built_season_file(season, "team_game.parquet"),
        built_season_file(season, "player_game.parquet"),
    ]


def data_mtime() -> float:
    mtimes = [
        path.stat().st_mtime
        for path in [_gamelog_path(), *_pbp_paths()]
        if path.is_file()
    ]
    return max(mtimes) if mtimes else 0.0


def data_date(logs: pd.DataFrame | None = None) -> str | None:
    frame = logs
    if frame is None:
        path = _gamelog_path()
        if not path.is_file():
            return None
        frame = pd.read_parquet(path, columns=["game_date"])
    if frame.empty:
        return None
    stamp = pd.to_datetime(frame["game_date"]).max()
    return None if pd.isna(stamp) else str(stamp.date())


def engine_version() -> str:
    digest = hashlib.sha256()
    roots = [
        ROOT / "game_simulation_engine",
        ROOT / "models" / "saved_models",
        ROOT / "runtime.py",
        ROOT / "server.py",
    ]
    for root in roots:
        paths = [root] if root.is_file() else sorted(root.rglob("*"))
        for path in paths:
            if not path.is_file():
                continue
            if path.suffix in {".pyc", ".pyo"}:
                continue
            digest.update(str(path.relative_to(ROOT)).encode())
            digest.update(path.read_bytes())
    digest.update((data_date() or "").encode())
    return digest.hexdigest()[:16]


def load_state(*, force: bool = False) -> dict[str, Any]:
    global _STATE, _DATA_MTIME
    mtime = data_mtime()
    with _LOCK:
        if _STATE is not None and not force and mtime == _DATA_MTIME:
            return _STATE
        logs = load_playerlogs()
        logs["game_date"] = pd.to_datetime(logs["game_date"])
        season = current_nba_season(datetime.now(PACIFIC).date())
        stints = load_built_stints(season)
        if stints is None:
            stints = pd.DataFrame(
                columns=["game_id", "team_id", "period", "lineup", "min", "plus_minus"]
            )
        possessions = Possessions(
            season, team_games=built_season_file(season, "team_game.parquet")
        )
        saved = joblib.load(XGBoostMinutesModel.SAVED_MODEL_PATH)
        _STATE = {
            "logs": logs,
            "season": season,
            "stints": stints,
            "models": {
                "usage": Usage.from_logs(season),
                "scoring": Scoring.from_logs(season),
                "assists": Assists.from_logs(season),
                "rebounds": Rebounds.from_logs(season),
                "minutes": MinutesDistribution.load(),
                "pace_sd": possessions.sd,
                "minutes_model": saved,
            },
            "possessions": possessions,
            "data_date": data_date(logs),
            "version": None,
        }
        _STATE["version"] = engine_version()
        _DATA_MTIME = mtime
        logger.info("loaded simulation data through %s", _STATE["data_date"])
        return _STATE


def maybe_reload() -> dict[str, Any]:
    return load_state(force=data_mtime() != _DATA_MTIME)


def health_payload() -> dict[str, Any]:
    try:
        state = maybe_reload()
    except Exception as exc:
        logger.exception("simulation data failed to load")
        return {"ok": False, "error": str(exc)}
    last = state.get("data_date")
    stale = False
    if last:
        stale = date.fromisoformat(last) < (datetime.now(PACIFIC).date() - timedelta(days=3))
        if stale:
            logger.warning("simulation data is more than 3 days behind: %s", last)
    return {
        "ok": True,
        "data_date": last,
        "data_stale": stale,
        "version": state.get("version"),
    }


def _is_out(status: str | None) -> bool:
    text = str(status or "").strip().casefold()
    return text == "out" or text.startswith("out ")


def _is_questionable(status: str | None, gtd: bool) -> bool:
    text = str(status or "").strip().casefold()
    return bool(gtd) or text in {"gtd", "questionable", "doubtful", "ques", "doubt"}


def _roster_from_logs(logs: pd.DataFrame, team: str, slate_date: str) -> pd.DataFrame:
    prior = logs[logs["game_date"] < pd.Timestamp(slate_date)]
    if prior.empty:
        raise ValueError(f"{team} has no games in the game logs")
    # A player who later appeared for another team is no longer on this roster.
    latest = prior.sort_values("game_date").groupby("player_id", as_index=False).tail(1)
    latest = latest[latest["team_abbreviation"].eq(team)]
    if latest.empty:
        raise ValueError(f"{team} has no games in the game logs")
    return latest[["player_id", "team_id", "player_name"]].reset_index(drop=True)


def _index_keys(roster: pd.DataFrame) -> dict[str, int]:
    index: dict[str, int] = {}
    for row in roster.itertuples(index=False):
        pid = int(row.player_id)
        index[match_player_key(row.player_name)] = pid
        index[norm_name(row.player_name)] = pid
    return index


def _match_player(name: str, index: dict[str, int]) -> int | None:
    for key in (match_player_key(name), norm_name(name)):
        if key and key in index:
            return index[key]
    return None


def _roster_names(roster: pd.DataFrame) -> set[str]:
    return {norm_name(name) for name in roster["player_name"]}


def _news_from_site(
    players: list[dict[str, Any]],
    locked: dict[str, float],
    roster_names: set[str] | None = None,
) -> dict[str, Any]:
    starters: set[str] = set()
    out: set[str] = set()
    questionable: set[str] = set()
    for player in players:
        name = norm_name(player["name"])
        if roster_names is not None and name not in roster_names:
            continue
        ruled_out = bool(player.get("out")) or _is_out(player.get("injury_status"))
        if player["key"] in locked and float(locked[player["key"]]) <= 0:
            ruled_out = True
        if ruled_out:
            out.add(name)
            continue
        if player.get("starter"):
            starters.add(name)
        if _is_questionable(player.get("injury_status"), bool(player.get("gtd"))):
            questionable.add(name)
    return {
        "starters": starters,
        "out": out,
        "questionable": questionable,
        "confirmed": False,
        "fetched_at": None,
    }


def _related_logs(logs: pd.DataFrame, tonight: pd.DataFrame) -> pd.DataFrame:
    """Log rows that can change tonight's features. The rest of the league cannot.

    Keeps every game of anyone who has played for either team or is on tonight's
    list, plus their teammates in those games, which team minutes and ranks need.
    """
    teams = logs["team_id"].isin(tonight["team_id"])
    players = set(logs.loc[teams, "player_id"]) | set(tonight["player_id"])
    theirs = teams | logs["player_id"].isin(players)
    team_games = pd.MultiIndex.from_frame(logs[["game_id", "team_id"]])
    return logs[team_games.isin(team_games[theirs.to_numpy()])].reset_index(drop=True)


def _available(rows: pd.DataFrame, news: dict[str, Any]) -> pd.DataFrame:
    """Tonight's rows without the out players.

    The minutes model ranks teammates within these rows. It was trained on
    games where only players who appeared have a row, so an out player left in
    would keep his rank and hold his backup down.
    """
    return rows[~rows["player_name"].map(norm_name).isin(news["out"])]


def _predict_minutes(logs, tonight, starters, saved) -> dict[int, float]:
    logs = _related_logs(logs, tonight)
    live = build_live_features(logs, tonight, starters=starters)
    if "coach_roation_last_10" in saved.feature_names_in_:
        live = live.rename(columns={"coach_rotation_last_10": "coach_roation_last_10"})
    model = XGBoostMinutesModel(live)
    model.model = saved
    model.feature_columns = list(saved.feature_names_in_)
    return dict(zip(live["player_id"].astype(int), model.predict(live)))


def _side_rows(team, opponent, home, logs, season, slate_date, roster) -> pd.DataFrame:
    ids = logs.loc[logs["team_abbreviation"].eq(team), "team_id"]
    if ids.empty:
        raise ValueError(f"{team} has no games in the game logs")
    side = roster.copy()
    positions = (
        logs.sort_values("game_date").groupby("player_id").tail(1).set_index("player_id")["pos"]
        if "pos" in logs.columns
        else pd.Series(dtype=object)
    )
    side = side.assign(
        team_abbreviation=team,
        pos=side["player_id"].map(positions),
        game_id="-".join([slate_date, *((opponent, team) if home else (team, opponent))]),
        game_date=slate_date,
        season_year=season,
        matchup=f"{team} vs. {opponent}" if home else f"{team} @ {opponent}",
        start_position="",
    )
    return side.drop_duplicates("player_id").reset_index(drop=True)


def _project_team(team, news, ctx, roster, use_caps=True):
    caps = {} if use_caps else {"cap_min_games": 10**6}
    rotation = Rotations(
        team,
        ctx["predictions"],
        ctx["logs"],
        ctx["stints"],
        as_of=ctx["date"],
        season=ctx["season"],
        **caps,
    )
    sheet = rotation.project(
        news, roster=roster, use_lineups=not ctx["stints"].empty, redistribute=False
    )
    minutes = sheet["proj_min"]
    if abs(minutes.sum() - 240) > 1e-6:
        raise ValueError(f"{team} minutes sum to {minutes.sum():.1f}, not 240")
    return sheet


def _apply_locks(sheet: pd.DataFrame, locked_by_id: dict[int, float]) -> pd.DataFrame:
    if not locked_by_id:
        return sheet
    out = sheet.copy()
    for player_id, minutes in locked_by_id.items():
        if player_id in out.index:
            out.at[player_id, "proj_min"] = max(0.0, float(minutes))
    playing = out["proj_min"] > 0
    locked_ids = [pid for pid in locked_by_id if pid in out.index]
    unlocked = [pid for pid in out.index[playing] if pid not in locked_ids]
    locked_sum = float(sum(max(0.0, locked_by_id[pid]) for pid in locked_ids))
    remaining = max(0.0, 240.0 - locked_sum)
    if unlocked:
        weights = out.loc[unlocked, "proj_min"].clip(lower=0)
        if float(weights.sum()) <= 0:
            weights = pd.Series(1.0, index=unlocked)
        scaled = scale_to_total(weights, total=remaining)
        out.loc[unlocked, "proj_min"] = scaled
    for pid in locked_ids:
        out.at[pid, "proj_min"] = max(0.0, float(locked_by_id[pid]))
    return out


def _starters_frame(players: list[dict[str, Any]], home: str, away: str) -> pd.DataFrame:
    rows = []
    for player in players:
        if not player.get("starter"):
            continue
        team = home if player.get("team") == "home" else away
        rows.append(
            {
                "team": team,
                "player_name": player["name"],
                "position": player.get("position"),
            }
        )
    return pd.DataFrame(rows, columns=["team", "player_name", "position"])


def prepare_game(payload: dict[str, Any]) -> dict[str, Any]:
    state = maybe_reload()
    slate_date = str(payload["game_date"])
    home = str(payload["home"]).upper()
    away = str(payload["away"]).upper()
    players = list(payload.get("players") or [])
    locked = {str(k): float(v) for k, v in (payload.get("locked_minutes") or {}).items()}
    logs = state["logs"]
    logs = logs[logs["game_date"] < pd.Timestamp(slate_date)].reset_index(drop=True)
    season = current_nba_season(date.fromisoformat(slate_date))
    home_roster = _roster_from_logs(state["logs"], home, slate_date)
    away_roster = _roster_from_logs(state["logs"], away, slate_date)
    home_index = _index_keys(home_roster)
    away_index = _index_keys(away_roster)
    unmatched: list[str] = []
    id_by_key: dict[str, int] = {}
    for player in players:
        index = home_index if player.get("team") == "home" else away_index
        pid = _match_player(player["name"], index)
        if pid is None:
            unmatched.append(player["name"])
            continue
        id_by_key[player["key"]] = pid
    home_players = [p for p in players if p.get("team") == "home"]
    away_players = [p for p in players if p.get("team") == "away"]
    home_news = _news_from_site(home_players, locked, _roster_names(home_roster))
    away_news = _news_from_site(away_players, locked, _roster_names(away_roster))
    home_rows = _side_rows(home, away, True, logs, season, slate_date, home_roster)
    away_rows = _side_rows(away, home, False, logs, season, slate_date, away_roster)
    tonight = pd.concat(
        [_available(home_rows, home_news), _available(away_rows, away_news)],
        ignore_index=True,
    )
    starters = _starters_frame(players, home, away)
    predictions = _predict_minutes(
        logs, tonight, starters, state["models"]["minutes_model"]
    )
    ctx = {
        "date": slate_date,
        "season": season,
        "logs": logs,
        "stints": state["stints"],
        "predictions": predictions,
    }
    sheets = {}
    notes: list[str] = []
    for side, team, news, roster in (
        ("home", home, home_news, home_roster),
        ("away", away, away_news, away_roster),
    ):
        try:
            sheets[side] = _project_team(team, news, ctx, roster)
        except ValueError as error:
            if CAPS_ERROR not in str(error):
                raise
            sheets[side] = _project_team(team, news, ctx, roster, use_caps=False)
            notes.append(f"{team} minute caps were lifted: too few available players.")
    locked_ids = {
        id_by_key[key]: minutes
        for key, minutes in locked.items()
        if key in id_by_key
    }
    sheets["home"] = _apply_locks(sheets["home"], locked_ids)
    sheets["away"] = _apply_locks(sheets["away"], locked_ids)
    pace = state["possessions"].expected(
        home,
        away,
        before=slate_date,
        minutes_a=sheets["home"]["proj_min"],
        minutes_b=sheets["away"]["proj_min"],
    )
    return {
        "state": state,
        "home": home,
        "away": away,
        "date": slate_date,
        "sheets": sheets,
        "pace": float(pace),
        "id_by_key": id_by_key,
        "unmatched": unmatched,
        "notes": notes,
        "locked_ids": locked_ids,
        "players": players,
    }


def expected_minutes(payload: dict[str, Any]) -> dict[str, Any]:
    prepared = prepare_game(payload)
    minutes: dict[str, float] = {}
    for player in prepared["players"]:
        pid = prepared["id_by_key"].get(player["key"])
        side = "home" if player.get("team") == "home" else "away"
        sheet = prepared["sheets"][side]
        if pid is None or pid not in sheet.index:
            minutes[player["key"]] = 0.0
        else:
            minutes[player["key"]] = float(sheet.at[pid, "proj_min"])
    return {
        "minutes": minutes,
        "unmatched": prepared["unmatched"],
        "data_date": prepared["state"]["data_date"],
        "version": prepared["state"]["version"],
    }


def _targets(payload: dict[str, Any]) -> tuple[float | None, float | None]:
    score = payload.get("score_target")
    if score:
        return -float(score["home_margin"]), float(score["total"])
    margin = payload.get("market_margin")
    total = payload.get("market_total")
    spread = None if margin is None else -float(margin)
    return spread, None if total is None else float(total)


def _without_edits(payload: dict[str, Any]) -> dict[str, Any]:
    """The same game before the visitor changed any minutes."""
    locked = payload.get("locked_minutes") or {}
    players = [
        {**player, "out": _is_out(player.get("injury_status"))}
        if player["key"] in locked
        else player
        for player in payload.get("players") or []
    ]
    return {**payload, "players": players, "locked_minutes": {}}


def simulate_game(payload: dict[str, Any]) -> dict[str, Any]:
    prepared = prepare_game(payload)
    models = prepared["state"]["models"]
    n_sims = int(payload.get("runs") or 2000)
    seed = int(payload.get("seed") or 42)
    spread, total = _targets(payload)
    rating_margin = baseline = None
    if spread is None:
        rating_margin = expected_margin(
            prepared["state"]["logs"],
            prepared["home"],
            prepared["away"],
            prepared["date"],
        )
        if rating_margin is not None and prepared["locked_ids"]:
            # Measure the rating gap on the unedited lineup, so an edit still
            # moves the score by its full amount.
            before_edits = prepare_game(_without_edits(payload))
            baseline = (
                before_edits["sheets"]["home"],
                before_edits["sheets"]["away"],
                before_edits["pace"],
            )

    def run(sheets):
        engine = SimulateGame(
            models["usage"],
            models["scoring"],
            models["assists"],
            models["rebounds"],
            models["minutes"],
            pace_sd=models["pace_sd"],
            seed=seed,
        )
        return engine.run(
            sheets["home"],
            sheets["away"],
            prepared["pace"],
            n=n_sims,
            before=prepared["date"],
            target_spread=spread,
            target_total=total,
            locked_minutes=prepared["locked_ids"] or None,
            rating_margin=rating_margin,
            rating_baseline=baseline,
        )

    try:
        player_rows, games = run(prepared["sheets"])
    except ValueError as error:
        if CAPS_ERROR not in str(error):
            raise
        prepared["notes"].append("Minute caps were lifted: too few available players.")
        player_rows, games = run(
            {k: s.drop(columns="min_cap") for k, s in prepared["sheets"].items()}
        )

    keys = [player["key"] for player in prepared["players"]]
    team_score = np.column_stack(
        [
            games["away_pts"].to_numpy(dtype=np.int16),
            games["home_pts"].to_numpy(dtype=np.int16),
        ]
    )
    stats = np.zeros((n_sims, len(keys), len(STATS)), dtype=np.int16)
    minutes = np.zeros((n_sims, len(keys)), dtype=np.float32)
    id_to_col = {
        pid: col
        for col, key in enumerate(keys)
        if (pid := prepared["id_by_key"].get(key)) is not None
    }
    if not player_rows.empty and id_to_col:
        cols = player_rows["player_id"].map(id_to_col)
        keep = cols.notna()
        sims = player_rows.loc[keep, "sim"].to_numpy(dtype=np.int32)
        col_idx = cols.loc[keep].to_numpy(dtype=np.int32)
        minutes[sims, col_idx] = player_rows.loc[keep, "min"].to_numpy(dtype=np.float32)
        for stat_i, stat in enumerate(STATS):
            stats[sims, col_idx, stat_i] = player_rows.loc[keep, _ENGINE_STATS[stat]].to_numpy(
                dtype=np.int16
            )
    unmatched_engine = []
    matched_ids = set(prepared["id_by_key"].values())
    scoring_ids = set(player_rows.loc[player_rows["pts"] > 0, "player_id"].astype(int))
    for pid in sorted(scoring_ids - matched_ids):
        unmatched_engine.append(str(pid))
    return {
        "team_score": team_score,
        "player_stats": stats,
        "player_minutes": minutes,
        "player_keys": np.array(keys),
        "stats": np.array(STATS),
        "data_date": np.array([prepared["state"]["data_date"] or ""]),
        "unmatched": np.array(prepared["unmatched"] + unmatched_engine),
        "version": np.array([prepared["state"]["version"] or ""]),
        "notes": prepared["notes"],
    }
