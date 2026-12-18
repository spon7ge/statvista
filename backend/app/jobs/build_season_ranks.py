"""Build NBA and WNBA season ranks from the log files already on disk.

From the directory the API runs in (`backend/` on this machine):

    PYTHONPATH=..:. python -m app.jobs.build_season_ranks --league all

This does not call stats.nba.com. A missing log file leaves the ranks file
in place and exits non-zero.
"""

from __future__ import annotations

import argparse
import json
import logging

from app.domains.betting import season_log_cache as cache
from app.domains.betting.season_ranks import build_ranks

logger = logging.getLogger(__name__)

LEAGUES = ("nba", "wnba")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Build season ranks from cached game logs")
    parser.add_argument("--league", default="all", choices=(*LEAGUES, "all"))
    args = parser.parse_args(argv)
    selected = LEAGUES if args.league == "all" else (args.league,)
    failed = False
    for league in selected:
        if not write_ranks_for_league(league):
            failed = True
    return 1 if failed else 0


def write_ranks_for_league(league: str) -> bool:
    """Replace `{league}_ranks.json` from the current log file.

    Returns false when the log file is missing or unreadable. The ranks file
    is left untouched in that case.
    """
    if league not in LEAGUES:
        raise ValueError(f"league must be nba or wnba, got: {league}")
    path = cache.CACHE_DIR / f"{league}.json"
    if not path.is_file():
        logger.warning("season ranks missing logs league=%s", league)
        return False
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("season ranks unreadable league=%s: %s", league, exc)
        return False
    if not isinstance(payload, dict):
        logger.warning("season ranks unreadable league=%s", league)
        return False
    document = build_ranks(payload, league=league)
    cache.write_json_atomic(cache.CACHE_DIR / f"{league}_ranks.json", document)
    teams = document["teams"]
    players = document["players"]
    logger.info(
        "season ranks league=%s teams=%d players=%d",
        league,
        len(teams) if isinstance(teams, dict) else 0,
        len(players) if isinstance(players, dict) else 0,
    )
    return True


if __name__ == "__main__":
    raise SystemExit(main())
