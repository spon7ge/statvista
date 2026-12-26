"""Refresh box scores and play-by-play into a staging copy, then swap.

A failed pull leaves the last good data/ in place. Lineups stay an offline
concern; web runs take starters and injuries from the site.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
PACIFIC = ZoneInfo("America/Los_Angeles")


def _last_game(folder: Path) -> str | None:
    path = folder / "silver" / "nba" / "2026-27" / "regular_season" / "player_gamelogs.parquet"
    if not path.is_file():
        matches = list((folder / "silver" / "nba").glob("*/regular_season/player_gamelogs.parquet"))
        if not matches:
            return None
        path = matches[-1]
    frame = pd.read_parquet(path, columns=["game_date"])
    if frame.empty:
        return None
    return str(pd.to_datetime(frame["game_date"]).max().date())


def _gamelog_paths(folder: Path) -> list[Path]:
    return sorted((folder / "silver" / "nba").glob("*/regular_season/player_gamelogs.parquet"))


def _ensure_line_columns(folder: Path, previous: Path | None) -> None:
    """Keep the columns play-by-play merge expects when Rotowire lines were skipped."""
    for path in _gamelog_paths(folder):
        logs = pd.read_parquet(path)
        missing = [name for name in ("game_total", "player_team_spread") if name not in logs.columns]
        if not missing and "team_spread" in logs.columns:
            continue
        if previous is not None:
            old_path = previous / path.relative_to(folder)
            if old_path.is_file():
                old = pd.read_parquet(old_path)
                keep = [
                    name
                    for name in ("game_id", "player_id", "game_total", "team_spread", "player_team_spread")
                    if name in old.columns
                ]
                if {"game_id", "player_id"} <= set(keep):
                    logs = logs.drop(
                        columns=[name for name in ("game_total", "team_spread", "player_team_spread") if name in logs.columns],
                        errors="ignore",
                    ).merge(old[keep], on=["game_id", "player_id"], how="left")
        for name in ("game_total", "team_spread", "player_team_spread"):
            if name not in logs.columns:
                logs[name] = pd.NA
        tmp = path.with_suffix(".parquet.tmp")
        logs.to_parquet(tmp, index=False)
        tmp.replace(path)


def _check(folder: Path) -> str:
    last = _last_game(folder)
    if not last:
        raise RuntimeError("staged data has no player gamelogs")
    pbp = list((folder / "PlayByPlay" / "built").glob("*/player_game.parquet"))
    if not pbp:
        raise RuntimeError("staged data has no built play-by-play")
    built = pd.read_parquet(pbp[-1])
    built.head(1)
    if "game_date" in built.columns:
        built_last = str(pd.to_datetime(built["game_date"]).max().date())
        if built_last < last:
            raise RuntimeError(
                f"built play-by-play stops at {built_last}, gamelogs reach {last}"
            )
    return last


def refresh() -> str:
    staging = ROOT / "data.staging"
    backup = ROOT / "data.backup"
    if staging.exists():
        shutil.rmtree(staging)
    if DATA.exists():
        shutil.copytree(DATA, staging)
    else:
        staging.mkdir(parents=True)
    # update_data.py writes ROOT/data. Point it at the staging tree by swapping
    # directories for the duration of the pull.
    live = DATA
    if live.exists():
        live.rename(backup)
    staging.rename(live)
    try:
        done = subprocess.run(
            [sys.executable, str(ROOT / "update_data.py"), "--stats"],
            cwd=ROOT,
        )
        _ensure_line_columns(live, backup if backup.exists() else None)
        if done.returncode:
            # Box scores can land even when play-by-play merge fails on missing line columns.
            from game_simulation_engine.data.loaders_helpers import current_nba_season

            rebuilt = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "src.pipeline.pbp",
                    "--season",
                    current_nba_season(datetime.now(PACIFIC).date()),
                ],
                cwd=ROOT,
            )
            if rebuilt.returncode:
                raise RuntimeError("update_data.py --stats failed")
        last = _check(live)
    except Exception:
        if live.exists():
            shutil.rmtree(live)
        if backup.exists():
            backup.rename(live)
        raise
    if backup.exists():
        shutil.rmtree(backup)
    print(f"data through {last}", flush=True)
    return last


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        refresh()
    except Exception as exc:
        print(f"refresh failed, kept last good data: {exc}", file=sys.stderr)
        return 1
    print(datetime.now(PACIFIC).isoformat(timespec="seconds"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
