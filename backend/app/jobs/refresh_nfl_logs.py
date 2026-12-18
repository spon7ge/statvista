"""Re-pull every nflverse table into the NFL cache.

From the repo root:

    PYTHONPATH=backend:. python -m app.jobs.refresh_nfl_logs

The current season is always pulled. Last season is pulled when its manifest
is missing or labeled with a different year. ``--force-prev`` pulls it anyway.

A failed or unexpectedly empty table leaves the last good files in place.
Run this once a week. The stats container does that on Tuesday at
SEASON_LOGS_RUN_AT.
"""

from __future__ import annotations

import argparse
import logging
import os
import time

from app.domains.betting import nfl_log_cache as cache
from app.domains.betting import nfl_log_fetch as fetch
from app.domains.betting.nfl_log_fetch import NflDataset

logger = logging.getLogger(__name__)

# GitHub release downloads, not stats.nba.com. A short gap keeps the burst small.
PAUSE_SECONDS = 0.5


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Refresh the weekly NFL cache")
    parser.add_argument(
        "--force-prev",
        action="store_true",
        help="Re-pull last season even when its manifest already matches that year",
    )
    args = parser.parse_args(argv)
    season = fetch.current_nfl_season()
    current_ok = refresh_side(season, previous=False, force=True)
    prev_ok = refresh_side(season - 1, previous=True, force=args.force_prev)
    return 0 if current_ok and prev_ok else 1


def refresh_side(season: int, *, previous: bool, force: bool) -> bool:
    started = time.perf_counter()
    existing = cache.read_manifest(previous=previous)
    if (
        previous
        and not force
        and existing is not None
        and existing.get("season") == season
    ):
        logger.info("nfl logs prev skipped season=%s", season)
        return True
    specs = [spec for spec in fetch.DATASETS if spec.seasonal or not previous]
    incoming = cache.CACHE_DIR / f"{'nfl_prev' if previous else 'nfl'}.{os.getpid()}.incoming"
    cache.discard_dir(incoming)
    incoming.mkdir(parents=True)
    counts: dict[str, int] = {}
    stored_season = existing.get("season") if existing is not None else None
    stored_counts = existing.get("datasets") if existing is not None else {}
    if not isinstance(stored_counts, dict):
        stored_counts = {}
    try:
        for index, spec in enumerate(specs):
            if index > 0 and PAUSE_SECONDS:
                time.sleep(PAUSE_SECONDS)
            frame = _pull(spec, season if spec.seasonal else None)
            if frame is None:
                return False
            previous_rows = stored_counts.get(spec.name, 0)
            if (
                stored_season == season
                and isinstance(previous_rows, int)
                and not isinstance(previous_rows, bool)
                and previous_rows > 0
                and frame.height == 0
            ):
                logger.warning(
                    "nfl log empty dataset=%s season=%s",
                    spec.name,
                    season,
                )
                return False
            frame.write_parquet(incoming / f"{spec.name}.parquet")
            counts[spec.name] = int(frame.height)
        cache.swap_table_dir(incoming, previous=previous)
        cache.write_manifest(previous=previous, season=season, datasets=counts)
    finally:
        cache.discard_dir(incoming)
    logger.info(
        "nfl logs season=%s previous=%s tables=%s rows=%s secs=%.1f",
        season,
        int(previous),
        len(counts),
        sum(counts.values()),
        time.perf_counter() - started,
    )
    return True


def _pull(spec: NflDataset, season: int | None):
    try:
        return fetch.fetch_dataset(spec, season)
    except Exception as exc:
        if _release_missing(exc) or _outside_published_seasons(exc):
            logger.warning(
                "nfl log not published dataset=%s season=%s",
                spec.name,
                season,
            )
            return _empty_table()
        logger.warning("nfl log fetch failed dataset=%s season=%s: %s", spec.name, season, exc)
        return None


def _outside_published_seasons(exc: BaseException) -> bool:
    """True when this season is outside the years nflverse has released for that table.

    Participation, for example, stops one season behind the current year.
    """
    return isinstance(exc, ValueError) and str(exc).startswith("Season must be between ")


def _release_missing(exc: BaseException) -> bool:
    """True when nflverse has no file yet, such as postseason stats before the playoffs."""
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        response = getattr(current, "response", None)
        if getattr(response, "status_code", None) == 404:
            return True
        current = current.__cause__
    return False


def _empty_table():
    import polars as pl

    return pl.DataFrame()


if __name__ == "__main__":
    raise SystemExit(main())
