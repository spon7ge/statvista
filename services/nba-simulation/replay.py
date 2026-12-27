"""Replay past games with only earlier data, then score the engine on them.

    python replay.py --start 2026-12-04 --end 2026-12-22 --out after.pkl
    python replay.py --compare before.pkl after.pkl
    python replay.py --calibrate after.pkl --calibration-out calibration.json

Real starters are used. A player who sat out counts as out if he averaged 12 or
more minutes in his last 10 games, or missed the team's last three games. Other
scratches stay available, because a live run would not know about them. Prop
lines are the player's last-10 average, rounded down to a half point, not book
lines. Nothing here is used by the live service.
"""

import argparse
import json
import os
import pickle
import warnings
from functools import partial
from multiprocessing import Pool

os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import runtime
from game_simulation_engine.simulations.simulation import SimulateGame

KEEP = {"pts": "pts", "reb": "reb", "ast": "ast", "fg3m": "fg3_m"}
MIN_LINE = {"pts": 6.0, "reb": 2.5, "ast": 2.0, "fg3m": 1.0}
COMBOS = {
    "pts_rebs": ("pts", "reb"),
    "pts_asts": ("pts", "ast"),
    "rebs_asts": ("reb", "ast"),
    "pts_rebs_asts": ("pts", "reb", "ast"),
}
PILOT_GAMES = 250
_ARGS = None


def games_table(logs):
    """One row per game. team_spread is the home line, so its sign is flipped."""
    teams = logs.drop_duplicates(["game_id", "team_id"])
    is_home = teams["matchup"].str.contains("vs.", regex=False)
    home = teams[is_home].set_index("game_id")
    away = teams[~is_home].drop_duplicates("game_id").set_index("game_id")
    table = pd.DataFrame(
        {
            "date": home["game_date"],
            "home": home["team_abbreviation"],
            "away": away["team_abbreviation"],
            "margin": home["team_pts"] - away["team_pts"],
            "total": home["team_pts"] + away["team_pts"],
            "line_margin": -home["team_spread"],
            "line_total": home["game_total"],
        }
    )
    return table.dropna().sort_values("date")


def _players(game_id, game, logs):
    prior = logs[logs["game_date"] < game["date"]]
    box = logs[logs["game_id"].eq(game_id)]
    rows = []
    for side in ("home", "away"):
        team = game[side]
        roster = runtime._roster_from_logs(logs, team, str(game["date"].date()))
        mine = box[box["team_abbreviation"].eq(team)]
        played = set(mine["player_id"].astype(int))
        started = mine["start_position"].fillna("").str.strip().ne("")
        starters = set(mine.loc[started, "player_id"].astype(int))
        history = prior[prior["team_abbreviation"].eq(team)].sort_values("game_date")
        last3 = history["game_id"].drop_duplicates().tail(3)
        recent = set(history.loc[history["game_id"].isin(last3), "player_id"].astype(int))
        for row in roster.itertuples(index=False):
            pid = int(row.player_id)
            minutes = prior.loc[prior["player_id"].eq(pid)].sort_values("game_date")["min"]
            out = pid not in played and (pid not in recent or minutes.tail(10).mean() >= 12)
            rows.append(
                {
                    "key": str(pid),
                    "name": row.player_name,
                    "team": side,
                    "starter": pid in starters,
                    "out": out,
                }
            )
    return rows, box.drop_duplicates("player_id").set_index("player_id")


def _replay(item):
    game_id, game = item
    try:
        return _replay_game(game_id, game)
    except Exception as error:  # one bad game should not end the run
        return {"game_id": game_id, "error": repr(error)}


def _replay_game(game_id, game):
    warnings.simplefilter("ignore")
    state = runtime.load_state()
    logs = state["logs"]
    players, box = _players(game_id, game, logs)
    payload = {
        "game_date": str(game["date"].date()),
        "home": game["home"],
        "away": game["away"],
        "players": players,
        "runs": _ARGS.runs,
        "seed": int(str(game_id)[-5:]),
    }
    if _ARGS.mode == "vegas":
        payload |= {
            "market_margin": game["line_margin"],
            "market_total": game["line_total"],
        }
    result = runtime.simulate_game(payload)
    score = result["team_score"].astype(int)
    margin, total = score[:, 1] - score[:, 0], score.sum(axis=1)
    summary = {
        "game_id": game_id,
        **game.to_dict(),
        "sim_margin": margin.mean(),
        "sim_margin_sd": margin.std(),
        "sim_total": total.mean(),
        "sim_total_sd": total.std(),
        "home_win": (margin > 0).mean(),
        "sim_20": (np.abs(margin) >= 20).mean(),
        "margin_in_80": np.quantile(margin, 0.1) <= game["margin"] <= np.quantile(margin, 0.9),
        "total_in_80": np.quantile(total, 0.1) <= game["total"] <= np.quantile(total, 0.9),
    }
    prior = logs[logs["game_date"] < game["date"]].sort_values("game_date")
    stat_names = result["stats"].tolist()
    minutes_rows, prop_rows = [], []
    for column, player in enumerate(players):
        pid = int(player["key"])
        minutes = result["player_minutes"][:, column]
        actual = float(box.at[pid, "min"]) if pid in box.index else 0.0
        if player["out"] or not (minutes.any() or actual):
            continue
        minutes_rows.append((game_id, pid, float(minutes.mean()), actual))
        on = minutes > 0
        history = prior[prior["player_id"].eq(pid)].tail(10)
        if on.mean() < 0.5 or actual <= 0 or len(history) < 5:
            continue
        for index, name in enumerate(stat_names):
            engine_name = runtime._ENGINE_STATS[name]
            log_name = KEEP[engine_name]
            average = history[log_name].mean()
            if average < MIN_LINE[engine_name]:
                continue
            line = np.floor(average) + 0.5
            values = result["player_stats"][on, column, index]
            real = float(box.at[pid, log_name])
            prop_rows.append(
                (game_id, pid, name, line, (values > line).mean(), real > line, values.mean(), real)
            )
        for name, parts in COMBOS.items():
            average = sum(history[part].mean() for part in parts)
            line = np.floor(average) + 0.5
            values = np.zeros(int(on.sum()), dtype=float)
            real = 0.0
            for part in parts:
                index = stat_names.index(
                    next(site for site, engine in runtime._ENGINE_STATS.items() if engine == part)
                )
                values = values + result["player_stats"][on, column, index]
                real += float(box.at[pid, part])
            prop_rows.append(
                (game_id, pid, name, line, (values > line).mean(), real > line, values.mean(), real)
            )
    return {"game_id": game_id, "game": summary, "minutes": minutes_rows, "props": prop_rows}


def _engine_kwargs(args):
    kwargs = {
        "market_pilot_n": PILOT_GAMES,
        "score_time": getattr(args, "score_time", "off") == "on",
    }
    if getattr(args, "margin_reversion", None) is not None:
        kwargs["margin_reversion"] = args.margin_reversion
    if getattr(args, "total_reversion", None) is not None:
        kwargs["total_reversion"] = args.total_reversion
    return kwargs


def _load_replay_state(args):
    state = runtime.load_state()
    want_events = getattr(args, "defense_events", "off") == "on"
    if state["models"]["scoring"].defense_events != want_events:
        from game_simulation_engine.scoring.scoring import Scoring

        state["models"]["scoring"] = Scoring.from_logs(
            state["season"], defense_events=want_events
        )
    return state


def _init_worker(args):
    """macOS starts workers with spawn, so they do not inherit parent globals."""
    global _ARGS
    _ARGS = args
    runtime.SimulateGame = partial(SimulateGame, **_engine_kwargs(args))
    state = _load_replay_state(args)
    runtime.maybe_reload = lambda: state


def replay(args):
    global _ARGS
    _ARGS = args
    # Smaller search batches than live runs, to keep a replay quick.
    runtime.SimulateGame = partial(SimulateGame, **_engine_kwargs(args))
    state = _load_replay_state(args)
    runtime.maybe_reload = lambda: state
    table = games_table(state["logs"])
    dates = table["date"]
    table = table[(dates >= args.start) & (dates <= args.end)]
    with Pool(args.workers, initializer=_init_worker, initargs=(args,)) as pool:
        rows = pool.map(_replay, [(i, row) for i, row in table.iterrows()], chunksize=2)
    failed = [row for row in rows if "error" in row]
    for row in failed[:10]:
        print("failed", row["game_id"], row["error"])
    rows = [row for row in rows if "error" not in row]
    if not rows:
        raise SystemExit("no games replayed")
    out = {
        "games": pd.DataFrame([row["game"] for row in rows]).set_index("game_id"),
        "minutes": pd.DataFrame(
            [m for row in rows for m in row["minutes"]],
            columns=["game_id", "player_id", "sim", "real"],
        ),
        "props": pd.DataFrame(
            [p for row in rows for p in row["props"]],
            columns=["game_id", "player_id", "stat", "line", "p_over", "hit", "sim", "real"],
        ),
    }
    with open(args.out, "wb") as handle:
        pickle.dump(out, handle)
    print(f"{len(rows)} games replayed, {len(failed)} failed")
    return out


def metrics(run):
    games, minutes, props = run["games"], run["minutes"], run["props"]
    won = games["margin"].gt(0)
    out = {
        "games": len(games),
        "margin sd, engine": np.sqrt((games["sim_margin_sd"] ** 2).mean()),
        "margin miss sd, betting line": (games["margin"] - games["line_margin"]).std(),
        "total sd, engine": np.sqrt((games["sim_total_sd"] ** 2).mean()),
        "total miss sd, betting line": (games["total"] - games["line_total"]).std(),
        "margins inside the 80% range": games["margin_in_80"].mean(),
        "totals inside the 80% range": games["total_in_80"].mean(),
        "decided by 20+, engine": games["sim_20"].mean(),
        "decided by 20+, real": games["margin"].abs().ge(20).mean(),
        "average total, engine minus real": (games["sim_total"] - games["total"]).mean(),
        "margin gap to betting line (rmse)": np.sqrt(
            ((games["sim_margin"] - games["line_margin"]) ** 2).mean()
        ),
        "margin error (rmse)": np.sqrt(((games["sim_margin"] - games["margin"]) ** 2).mean()),
        "win chance error (Brier)": ((games["home_win"] - won) ** 2).mean(),
        "minutes error": (minutes["sim"] - minutes["real"]).abs().mean(),
        "over chance error (Brier)": ((props["p_over"] - props["hit"]) ** 2).mean(),
        "over chance, engine": props["p_over"].mean(),
        "overs hit, real": props["hit"].mean(),
    }
    for stat, rows in props.groupby("stat"):
        out[f"{stat} error"] = (rows["sim"] - rows["real"]).abs().mean()
    return pd.Series(out)


def report(runs):
    """Metrics side by side, on the games every run has."""
    shared = set.intersection(*(set(run["games"].index) for run in runs.values()))
    same = {}
    for name, run in runs.items():
        same[name] = {
            "games": run["games"].loc[run["games"].index.isin(shared)],
            "minutes": run["minutes"][run["minutes"]["game_id"].isin(shared)],
            "props": run["props"][run["props"]["game_id"].isin(shared)],
        }
    print(pd.DataFrame({name: metrics(run) for name, run in same.items()}).round(4).to_string())
    edges = [0, 0.3, 0.4, 0.5, 0.6, 0.7, 1]
    for name, run in same.items():
        rows = run["props"].assign(bin=pd.cut(run["props"]["p_over"], edges))
        print(f"\n{name}: engine's over chance against how often it hit")
        print(
            rows.groupby("bin", observed=True)
            .agg(props=("hit", "size"), said=("p_over", "mean"), real=("hit", "mean"))
            .round(3)
            .to_string()
        )


def fit_calibration(props, prior=25.0):
    """{stat: [a, b]} for real chance = sigmoid(a + b * logit(engine's over chance)).

    A penalized logistic fit. `prior` pulls it toward leaving chances alone.
    """
    fitted = {}
    for stat, rows in props.groupby("stat"):
        p = rows["p_over"].clip(0.01, 0.99).to_numpy(dtype=float)
        x = np.column_stack([np.ones(len(p)), np.log(p / (1 - p))])
        y = rows["hit"].to_numpy(dtype=float)
        start = beta = np.array([0.0, 1.0])
        for _ in range(50):
            q = 1 / (1 + np.exp(-x @ beta))
            hessian = (x * (q * (1 - q))[:, None]).T @ x + prior * np.eye(2)
            step = np.linalg.solve(hessian, x.T @ (y - q) - prior * (beta - start))
            beta = beta + step
            if np.abs(step).max() < 1e-9:
                break
        fitted[stat] = [round(float(value), 4) for value in beta]
    return fitted


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", default="2026-11-15")
    parser.add_argument("--end", default="2100-01-01")
    parser.add_argument("--mode", choices=["model", "vegas"], default="model")
    parser.add_argument("--runs", type=int, default=400)
    parser.add_argument("--workers", type=int, default=max(1, min(4, os.cpu_count() or 1)))
    parser.add_argument("--out", default="replay.pkl")
    parser.add_argument("--compare", nargs="+", metavar="FILE")
    parser.add_argument("--calibrate", metavar="FILE")
    parser.add_argument("--calibration-out", default="calibration.json")
    parser.add_argument("--score-time", choices=["on", "off"], default="off")
    parser.add_argument("--defense-events", choices=["on", "off"], default="off")
    parser.add_argument("--margin-reversion", type=float, default=None)
    parser.add_argument("--total-reversion", type=float, default=None)
    args = parser.parse_args()
    if args.compare or args.calibrate:
        runs = {}
        for path in args.compare or [args.calibrate]:
            with open(path, "rb") as handle:
                runs[path] = pickle.load(handle)
        if args.compare:
            report(runs)
            return
        fitted = fit_calibration(runs[args.calibrate]["props"])
        with open(args.calibration_out, "w", encoding="utf-8") as handle:
            json.dump(fitted, handle, indent=2)
        print(fitted)
        return
    report({args.out: replay(args)})


if __name__ == "__main__":
    main()
