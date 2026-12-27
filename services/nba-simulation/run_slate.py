"""Simulate every game on a date and save the results as JSON for the website.

    python run_slate.py                      today's games (Pacific date)
    python run_slate.py --date 2026-12-10    another date
    python run_slate.py --game CHI@ORL       one game
    python run_slate.py --sims 2000          fewer simulations, faster

This is the notebook's slate run (main.ipynb / slate.ipynb) without the betting
steps. It writes output/<date>/index.json plus one file per game.
"""

import argparse
import json
import os
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import date as Date
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from game_simulation_engine.assists.assists import Assists
from game_simulation_engine.data.loaders import (
    load_playerlogs,
    load_teams_active_roster,
)
from game_simulation_engine.data.loaders_helpers import (
    LINEUP_DIR,
    built_season_file,
    current_nba_season,
)
from game_simulation_engine.data.pinnacle_lines import pinnacle_pre_tip_lines
from game_simulation_engine.minutes.minute_features import build_live_features
from game_simulation_engine.minutes.minutes_distribution import MinutesDistribution
from game_simulation_engine.minutes.minutes_model import XGBoostMinutesModel
from game_simulation_engine.minutes.rotations import Rotations
from game_simulation_engine.minutes.rotations_helper import (
    load_built_stints,
    load_rotowire,
    load_rotowire_matchups,
    norm_name,
)
from game_simulation_engine.possessions.possessions import Possessions
from game_simulation_engine.rebounds.rebounds import Rebounds
from game_simulation_engine.scoring.scoring import Scoring
from game_simulation_engine.simulations.simulation import SimulateGame
from game_simulation_engine.team_outcome.team_outcome import TeamOutcome
from game_simulation_engine.team_outcome.team_rating import expected_margin
from game_simulation_engine.usage.usage import Usage
from src.scrapers.snapshot_io import read_snapshot

PACIFIC = ZoneInfo("America/Los_Angeles")
PROPS_DIR = ROOT / "data" / "props"
ROSTER_DIR = ROOT / "data" / "rosters"
BASE_SEED = 42
CAPS_ERROR = "Not enough available players"
BOX = [
    "min", "pts", "reb", "ast", "tov", "fgm", "fga",
    "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb",
]
RANGES = ["min", "pts", "reb", "ast", "fg3m"]


# ---------- inputs ----------
def load_roster(season, slate_date, logs, offline):
    """(roster, where it came from). Live nba_api first, then the last saved copy.

    A past date, or no roster at all, uses each player's latest team in the
    game logs instead.
    """
    saved = ROSTER_DIR / f"{season}.parquet"
    if slate_date >= str(datetime.now(PACIFIC).date()):
        if not offline:
            try:
                roster = load_teams_active_roster(season)
                saved.parent.mkdir(parents=True, exist_ok=True)
                roster.to_parquet(saved, index=False)
                return roster, "nba_api"
            except Exception as error:
                print(f"Live roster unavailable: {error}", file=sys.stderr)
        if saved.is_file():
            return pd.read_parquet(saved), "saved copy"
    latest = (
        logs[logs["season_year"].eq(season)]
        .sort_values("game_date")
        .groupby("player_id", as_index=False)
        .tail(1)
    )
    roster = latest[["player_id", "team_id", "player_name"]].reset_index(drop=True)
    return roster, "game logs"


def load_starters(slate_date):
    """Starting fives from the date's newest lineup snapshot."""
    path = max(LINEUP_DIR.glob(f"rotowire_nba_{slate_date}_*.parquet"))
    rows = [
        {
            "team": side["team"],
            "player_name": player["name"],
            "position": player.get("position"),
        }
        for game in read_snapshot(path)["games"]
        for side in (game["away"], game["home"])
        for player in side["lineup"] or []
    ]
    return pd.DataFrame(rows, columns=["team", "player_name", "position"])


def load_lines(path, slate_date):
    """lines.json: {"2026-12-10": {"CHI@ORL": {"spread": -7.5, "total": 220.5}}}"""
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get(slate_date, {})


def game_lines(lines, home, away, slate_date):
    """(home spread, total, source). lines.json first, then Pinnacle snapshots."""
    row = lines.get(f"{away}@{home}")
    if row:
        return row.get("spread"), row.get("total"), "lines.json"
    spread, total = pinnacle_pre_tip_lines(PROPS_DIR, home, away, slate_date)
    source = None if spread is None and total is None else "pinnacle"
    return spread, total, source


def side_rows(team, opponent, home, ctx):
    """One row per active player on a team, plus its lineup news."""
    news = load_rotowire(LINEUP_DIR, team, date=ctx["date"])
    logs = ctx["logs"]
    ids = logs.loc[logs["team_abbreviation"].eq(team), "team_id"]
    if ids.empty:
        raise ValueError(f"{team} has no games in the game logs")
    side = ctx["roster"].loc[ctx["roster"]["team_id"].eq(int(ids.iloc[-1]))].copy()
    names = set(side["player_name"].map(norm_name))
    missing = news["starters"] - names
    if missing:
        raise ValueError(f"{team} starters not on the roster: {sorted(missing)}")
    notes = []
    unmatched = news["out"] - names
    if unmatched:
        # The engine stops on these. A site is better off with the game, flagged.
        notes.append(f"{team} out players not on the roster: {sorted(unmatched)}")
        news["out"] = news["out"] & names
    news["questionable"] = news["questionable"] & names
    side = side.assign(
        team_abbreviation=team,
        pos=side["player_id"].map(ctx["positions"]),
        game_id="-".join([ctx["date"], *((opponent, team) if home else (team, opponent))]),
        game_date=ctx["date"],
        season_year=ctx["season"],
        matchup=f"{team} vs. {opponent}" if home else f"{team} @ {opponent}",
        start_position="",
    )
    # Out players would hold their teammates' minute ranks down.
    side = side[~side["player_name"].map(norm_name).isin(news["out"])]
    return side.drop_duplicates("player_id").reset_index(drop=True), news, notes


# ---------- layers ----------
def predict_minutes(logs, tonight, starters):
    live = build_live_features(logs, tonight, starters=starters)
    saved = joblib.load(XGBoostMinutesModel.SAVED_MODEL_PATH)
    # The saved regressor was fit when this column was misspelled.
    if "coach_roation_last_10" in saved.feature_names_in_:
        live = live.rename(columns={"coach_rotation_last_10": "coach_roation_last_10"})
    model = XGBoostMinutesModel(live)
    model.model = saved
    model.feature_columns = list(saved.feature_names_in_)
    return dict(zip(live["player_id"].astype(int), model.predict(live)))


def project_team(team, news, ctx, use_caps=True):
    """Rotation sheet: projected minutes that add to 240, with usage and shot rates."""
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
        news,
        roster=ctx["roster"],
        use_lineups=not ctx["stints"].empty,
        redistribute=False,
    )
    minutes = sheet["proj_min"]
    if abs(minutes.sum() - 240) > 1e-6:
        raise ValueError(f"{team} minutes sum to {minutes.sum():.1f}, not 240")
    return sheet


def simulate(job, models, n_sims):
    """Run one game. If the minute caps cannot fill 240 minutes, run it uncapped."""

    def run(sheets):
        engine = SimulateGame(
            models["usage"],
            models["scoring"],
            models["assists"],
            models["rebounds"],
            models["minutes"],
            pace_sd=models["pace_sd"],
            seed=job["seed"],
        )
        return engine.run(
            sheets["home"],
            sheets["away"],
            job["pace"],
            n=n_sims,
            before=job["date"],
            target_spread=job["spread"],
            target_total=job["total"],
            rating_margin=job["rating_margin"],
        )

    try:
        return run(job["sheets"])
    except ValueError as error:
        if CAPS_ERROR not in str(error):
            raise
    job["notes"].append("Minute caps were lifted: too few available players.")
    return run({k: s.drop(columns="min_cap") for k, s in job["sheets"].items()})


# ---------- output ----------
def num(value, digits=1):
    return None if value is None or pd.isna(value) else round(float(value), digits)


def game_payload(job, players, sims, samples):
    names = pd.concat([s["name"] for s in job["sheets"].values()]).to_dict()
    outcome = TeamOutcome(players, sims, names=names)
    summary = outcome.summary()
    totals = outcome.team_stats()
    payload = {
        "id": f"{job['away']}-{job['home']}",
        "date": job["date"],
        "home": job["home"],
        "away": job["away"],
        "lineups": job["lineups"],
        "spread": job["spread"],
        "total": job["total"],
        "lines_source": job["lines_source"],
        "notes": job["notes"],
        "projection": {
            "home_win": num(summary["home_win"], 3),
            "away_win": num(summary["away_win"], 3),
            "home_pts": num(summary["home_pts"]),
            "away_pts": num(summary["away_pts"]),
            "margin": num(summary["margin"]),
            "total": num(summary["total"]),
            "overtime": num(summary["overtime"], 3),
            "pace": num(job["pace"]),
            "sims": len(sims),
        },
        "teams": {},
    }
    order = {}
    for side in ("home", "away"):
        sheet = job["sheets"][side]
        rows = players[players["team"].eq(side)].groupby("player_id")
        means = rows[BOX].mean().sort_values("min", ascending=False)
        low, mid, high = (rows[RANGES].quantile(q) for q in (0.1, 0.5, 0.9))
        order[side] = list(means.index)
        payload["teams"][side] = {
            "abbr": job[side],
            "totals": {k: num(v, 3 if k.endswith("pct") else 1) for k, v in totals.loc[side].items()},
            "players": [
                {
                    "id": int(pid),
                    "name": names[pid],
                    "starter": bool(sheet.at[pid, "starter"]),
                    "average": {k: num(means.at[pid, k]) for k in BOX},
                    "range": {
                        k: [num(low.at[pid, k]), num(mid.at[pid, k]), num(high.at[pid, k])]
                        for k in RANGES
                    },
                }
                for pid in means.index
            ],
        }
    # Single simulated games, for a "simulate" button that plays one out.
    boxes = players[players["sim"].lt(samples)].set_index(["sim", "team", "player_id"])[BOX]
    payload["sample_columns"] = BOX
    payload["samples"] = [
        {
            "home_pts": int(game.home_pts),
            "away_pts": int(game.away_pts),
            "overtimes": int(game.ot),
            # Rows follow the order of teams.<side>.players.
            **{
                side: [
                    [round(float(row[0]), 1), *(int(v) for v in row[1:])]
                    for row in (
                        boxes.loc[(game.sim, side, pid)].tolist() for pid in order[side]
                    )
                ]
                for side in ("home", "away")
            },
        }
        for game in sims.head(samples).itertuples()
    ]
    return payload


def write_json(path, payload):
    """Write beside the target, then swap, so the site never reads half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".tmp")
    partial.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
        encoding="utf-8",
    )
    partial.replace(path)


# ---------- run ----------
_MODELS = None


def _start_worker(models):
    global _MODELS
    _MODELS = models


def _run_job(job, n_sims, samples, out_dir):
    """Simulate and save one game. Returns (index row, None) or (None, reason)."""
    started = time.perf_counter()
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            players, sims = simulate(job, _MODELS, n_sims)
        job["notes"] += [
            str(w.message) for w in caught if issubclass(w.category, RuntimeWarning)
        ]
        payload = game_payload(job, players, sims, samples)
        write_json(out_dir / f"{payload['id']}.json", payload)
    except Exception as error:
        return None, f"simulation: {error}"
    row = {k: payload[k] for k in ("id", "home", "away", "lineups", "spread", "total", "notes", "projection")}
    row["file"] = f"{payload['id']}.json"
    print(f"{job['label']}: {time.perf_counter() - started:.0f}s", flush=True)
    return row, None


def build_jobs(args, slate_date, season):
    logs = load_playerlogs()
    logs["game_date"] = pd.to_datetime(logs["game_date"])
    # Only games already played by this date, so rerunning a past date is honest.
    logs = logs[logs["game_date"] < pd.Timestamp(slate_date)].reset_index(drop=True)
    if not logs["season_year"].eq(season).any():
        raise SystemExit(f"No {season} game logs before {slate_date}")
    roster, roster_source = load_roster(season, slate_date, logs, args.offline)
    positions = (
        logs.sort_values("game_date").groupby("player_id").tail(1).set_index("player_id")["pos"]
    )
    stints = load_built_stints(season)
    if stints is None:
        stints = pd.DataFrame(
            columns=["game_id", "team_id", "period", "lineup", "min", "plus_minus"]
        )
    ctx = {
        "date": slate_date,
        "season": season,
        "logs": logs,
        "roster": roster,
        "positions": positions,
        "stints": stints,
    }

    try:
        matchups = load_rotowire_matchups(LINEUP_DIR, slate_date)
    except ValueError as error:
        raise SystemExit(f"{error}. Run update_data.py --lineups first.") from error
    wanted = {game.upper().replace(" ", "") for game in args.game}
    if wanted:
        matchups = [m for m in matchups if f"{m[0]}@{m[1]}" in wanted]
        if not matchups:
            raise SystemExit(f"No matching games in the {slate_date} lineups")

    found, skipped = [], []
    for i, (away, home) in enumerate(matchups):
        label = f"{away}@{home}"
        try:
            home_rows, home_news, home_notes = side_rows(home, away, True, ctx)
            away_rows, away_news, away_notes = side_rows(away, home, False, ctx)
        except ValueError as error:
            skipped.append({"game": label, "reason": str(error)})
            continue
        found.append(
            (i, label, home, away, home_rows, away_rows, home_news, away_news, home_notes + away_notes)
        )
    if not found:
        return [], skipped, None, roster_source, logs

    tonight = pd.concat([rows for game in found for rows in game[4:6]], ignore_index=True)
    ctx["predictions"] = predict_minutes(logs, tonight, load_starters(slate_date))
    possessions = Possessions(season, team_games=built_season_file(season, "team_game.parquet"))
    models = {
        "usage": Usage.from_logs(season),
        "scoring": Scoring.from_logs(season),
        "assists": Assists.from_logs(season),
        "rebounds": Rebounds.from_logs(season),
        "minutes": MinutesDistribution.load(),
        "pace_sd": possessions.sd,
    }
    lines = load_lines(args.lines, slate_date)
    jobs = []
    for i, label, home, away, _, _, home_news, away_news, notes in found:
        try:
            sheets = {}
            for side, team, news in (("home", home, home_news), ("away", away, away_news)):
                try:
                    sheets[side] = project_team(team, news, ctx)
                except ValueError as error:
                    if CAPS_ERROR not in str(error):
                        raise
                    sheets[side] = project_team(team, news, ctx, use_caps=False)
                    notes.append(f"{team} minute caps were lifted: too few available players.")
            pace = possessions.expected(
                home,
                away,
                before=slate_date,
                minutes_a=sheets["home"]["proj_min"],
                minutes_b=sheets["away"]["proj_min"],
            )
            spread, total, source = game_lines(lines, home, away, slate_date)
        except ValueError as error:
            skipped.append({"game": label, "reason": f"rotation: {error}"})
            continue
        jobs.append(
            {
                "label": label,
                "date": slate_date,
                "home": home,
                "away": away,
                "seed": BASE_SEED + i,
                "sheets": sheets,
                "pace": float(pace),
                "spread": spread,
                "total": total,
                "lines_source": source,
                "rating_margin": expected_margin(logs, home, away, slate_date),
                "lineups": {
                    "home": "confirmed" if home_news["confirmed"] else "projected",
                    "away": "confirmed" if away_news["confirmed"] else "projected",
                    "fetched_at": home_news["fetched_at"],
                },
                "notes": notes,
            }
        )
    return jobs, skipped, models, roster_source, logs


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", help="YYYY-MM-DD, Pacific. Default: today")
    parser.add_argument("--game", action="append", default=[], help="AWAY@HOME; repeat for more")
    parser.add_argument("--sims", type=int, default=10_000, help="simulations per game")
    parser.add_argument("--samples", type=int, default=50, help="single simulated games to save")
    parser.add_argument("--workers",
        type=int,
        default=max(1, min(4, (os.cpu_count() or 2) - 1)),
        help="games to run at the same time",
    )
    parser.add_argument("--out", type=Path, default=ROOT / "output")
    parser.add_argument("--lines", type=Path, default=ROOT / "lines.json")
    parser.add_argument("--offline", action="store_true", help="do not call nba_api for rosters")
    args = parser.parse_args(argv)
    if args.sims < 1 or args.samples < 0 or args.workers < 1:
        parser.error("--sims and --workers must be at least 1, --samples at least 0")
    return args


def main(argv=None):
    args = parse_args(argv)
    slate_date = str(Date.fromisoformat(args.date) if args.date else datetime.now(PACIFIC).date())
    season = current_nba_season(Date.fromisoformat(slate_date))
    jobs, skipped, models, roster_source, logs = build_jobs(args, slate_date, season)

    out_dir = args.out / slate_date
    rows = []
    if jobs:
        with ProcessPoolExecutor(
            max_workers=min(args.workers, len(jobs)),
            initializer=_start_worker,
            initargs=(models,),
        ) as pool:
            futures = [
                (job["label"], pool.submit(_run_job, job, args.sims, args.samples, out_dir))
                for job in jobs
            ]
            for label, future in futures:
                row, reason = future.result()
                if row is None:
                    skipped.append({"game": label, "reason": reason})
                else:
                    rows.append(row)

    write_json(
        out_dir / "index.json",
        {
            "date": slate_date,
            "generated_at": datetime.now(PACIFIC).isoformat(timespec="seconds"),
            "stats_through": str(logs["game_date"].max().date()),
            "roster_source": roster_source,
            "games": rows,
            "skipped": skipped,
        },
    )
    for item in skipped:
        print(f"Skipped {item['game']}: {item['reason']}", file=sys.stderr)
    print(f"{len(rows)} games saved to {out_dir}")
    # A day without games is fine: the site gets an empty list.
    return 1 if skipped and not rows else 0


if __name__ == "__main__":
    raise SystemExit(main())
