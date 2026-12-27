"""Refresh what the simulation reads. Run it before run_slate.py.

    python update_data.py              stats, play-by-play, then lineups
    python update_data.py --lineups    only today's lineups (quick, repeat near tip-off)
    python update_data.py --stats      only box scores and play-by-play (once a day)

Stats come from stats.nba.com, which often blocks cloud servers. If the stats step
times out on your host, run it on your own computer and upload the data folder.
The first stats run downloads the whole season, so it is slow. Later runs only
download the new games' play-by-play and tracking.
"""

import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from game_simulation_engine.data.loaders_helpers import current_nba_season
from src.pipeline.pbp import assert_pbp_ready
from src.pipeline.silver.build import keep_line_columns


def step(title, *command):
    print(f"== {title}", flush=True)
    done = subprocess.run([sys.executable, "-m", *command], cwd=ROOT)
    if done.returncode:
        print(f"{title} failed. The files already in data/ are still there.", file=sys.stderr)
    return done.returncode == 0


def _gamelog_paths(season: str) -> list[Path]:
    folder = ROOT / "data" / "silver" / "nba" / season
    return sorted(folder.glob("*/player_gamelogs.parquet"))


def snapshot_line_columns(season: str) -> dict[Path, pd.DataFrame]:
    snapshots = {}
    for path in _gamelog_paths(season):
        snapshots[path] = pd.read_parquet(path)
    return snapshots


def ensure_line_columns(season: str, previous: dict[Path, pd.DataFrame] | None = None) -> None:
    """Put closing-line columns back after a stats rebuild so play-by-play can merge."""
    previous = previous or {}
    for path in _gamelog_paths(season):
        logs = pd.read_parquet(path)
        kept = keep_line_columns(logs, previous.get(path))
        tmp = path.with_suffix(".parquet.tmp")
        kept.to_parquet(tmp, index=False)
        tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stats", action="store_true")
    parser.add_argument("--lineups", action="store_true")
    args = parser.parse_args()
    both = not (args.stats or args.lineups)
    season = current_nba_season(datetime.now(ZoneInfo("America/Los_Angeles")).date())
    ok = True
    if args.stats or both:
        previous = snapshot_line_columns(season)
        stats = step("Box scores", "src.pipeline.clean", "--season", season, "--fetch")
        if stats:
            ensure_line_columns(season, previous)
        # Play-by-play looks up its games in the box scores, so it needs them first.
        pbp = stats and step("Play-by-play", "src.pipeline.pbp", "--season", season, "--fetch")
        if pbp:
            try:
                assert_pbp_ready(season, ROOT)
            except Exception as error:
                print(f"Play-by-play check failed: {error}", file=sys.stderr)
                pbp = False
        ok = bool(pbp)
    if args.lineups or both:
        ok = step("Lineups", "src.scrapers.nba.nba_rotowire_lineup") and ok
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
