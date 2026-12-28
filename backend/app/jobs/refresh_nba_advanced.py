"""Cache official NBA advanced stats for every player and season.

From the repo root:

    PYTHONPATH=backend:. python -m app.jobs.refresh_nba_advanced

One request returns the whole league for a season. The first run backfills
history; later runs refresh the current and previous seasons.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from pydantic import ValidationError

from app.domains.betting import season_log_cache as cache
from app.domains.betting import season_log_fetch as fetch
from app.domains.nba.player_advanced import FIELDS, cache_path, read_advanced_cache

logger = logging.getLogger(__name__)

# NBA.com's league advanced stats start with the 1996-97 season.
FIRST_SEASON = 1996
_STORED_FIELDS = (
    "PLAYER_ID",
    "PLAYER_NAME",
    "TEAM_ABBREVIATION",
    "TEAM_COUNT",
    *(source for _field, source, _scale, _digits in FIELDS),
)


def fetch_season(season: str) -> list[dict[str, Any]]:
    from nba_api.stats.endpoints.leaguedashplayerstats import LeagueDashPlayerStats

    endpoint = LeagueDashPlayerStats(
        season=season,
        measure_type_detailed_defense="Advanced",
        per_mode_detailed="PerGame",
        season_type_all_star="Regular Season",
        timeout=fetch.REQUEST_TIMEOUT_SECONDS,
    )
    payload = endpoint.get_dict()
    results = payload.get("resultSets") if isinstance(payload, dict) else None
    if not isinstance(results, list) or not results:
        raise ValueError("NBA advanced stats response has no result sets")
    block = results[0]
    if not isinstance(block, dict):
        raise ValueError("NBA advanced stats result is invalid")
    headers, rows = block.get("headers"), block.get("rowSet")
    if not isinstance(headers, list) or not isinstance(rows, list):
        raise ValueError("NBA advanced stats result has no headers or rows")
    required = {"PLAYER_ID", "PLAYER_NAME", "GP", "OFF_RATING"}
    if not required.issubset(headers):
        raise ValueError("NBA advanced stats result is missing required fields")
    output: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, list) or len(row) != len(headers):
            raise ValueError("NBA advanced stats row does not match its headers")
        mapped = dict(zip(headers, row))
        output.append({field: mapped.get(field) for field in _STORED_FIELDS})
    return output


def refresh() -> bool:
    current = int(cache.season_label("nba").split("-", 1)[0])
    try:
        seasons = read_advanced_cache()
    except (OSError, ValidationError) as exc:
        logger.warning("NBA advanced season cache unreadable; keeping it: %s", exc)
        return False

    success = True
    changed = False
    for year in range(current, FIRST_SEASON - 1, -1):
        season = f"{year}-{str(year + 1)[-2:]}"
        existing = seasons.get(season) or []
        if year < current - 1 and existing:
            continue
        time.sleep(fetch.PAUSE_SECONDS)
        try:
            rows = fetch_season(season)
        except Exception as exc:
            logger.warning("NBA advanced season fetch failed season=%s: %s", season, exc)
            success = False
            # Stop requesting from a host that may be blocking or unavailable.
            break
        if not rows:
            if year == current and not existing:
                # The new season has not started yet.
                continue
            logger.warning("NBA advanced season fetch empty season=%s", season)
            success = False
            continue
        seasons[season] = rows
        changed = True

    if changed:
        try:
            cache.write_json_atomic(cache_path(), {"seasons": seasons})
        except OSError as exc:
            logger.warning("NBA advanced season cache write failed: %s", exc)
            return False
    logger.info("NBA advanced seasons cached=%d success=%d", len(seasons), int(success))
    return success


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    return 0 if refresh() else 1


if __name__ == "__main__":
    raise SystemExit(main())
