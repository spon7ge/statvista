"""Games started from ESPN athlete season-average payloads."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_TIMEOUT_SECONDS = 12.0
_HEADERS = {"User-Agent": "Mozilla/5.0"}
_FETCH_LIMIT = 6
_STATS_URL = (
    "https://site.web.api.espn.com/apis/common/v3/sports/basketball/"
    "{league}/athletes/{athlete_id}/stats"
)


def games_started_from_athlete_stats(payload: dict[str, Any]) -> int | None:
    """Return GS from the latest regular-season averages row."""
    if not isinstance(payload, dict):
        return None
    categories = payload.get("categories")
    if not isinstance(categories, list):
        return None
    averages = next(
        (
            category
            for category in categories
            if isinstance(category, dict) and category.get("name") == "averages"
        ),
        None,
    )
    if averages is None:
        return None
    names = averages.get("names")
    rows = averages.get("statistics")
    if not isinstance(names, list) or not isinstance(rows, list):
        return None
    try:
        index = names.index("gamesStarted")
    except ValueError:
        return None

    latest: dict[str, Any] | None = None
    latest_year = -1
    for row in rows:
        if not isinstance(row, dict):
            continue
        season = row.get("season")
        year = season.get("year") if isinstance(season, dict) else None
        if not isinstance(year, int) or isinstance(year, bool):
            continue
        if year >= latest_year:
            latest = row
            latest_year = year
    if latest is None:
        return None
    stats = latest.get("stats")
    if not isinstance(stats, list) or index >= len(stats):
        return None
    try:
        return int(float(stats[index]))
    except (TypeError, ValueError):
        return None


async def fetch_games_started(league: str, player_ids: list[str]) -> dict[str, int]:
    """GS by ESPN athlete id. A failed player is omitted."""
    if league not in {"nba", "wnba"}:
        raise ValueError(f"league must be nba or wnba, got: {league}")

    limit = asyncio.Semaphore(_FETCH_LIMIT)

    async def one(
        client: httpx.AsyncClient, player_id: str
    ) -> tuple[str, int | None]:
        url = _STATS_URL.format(league=league, athlete_id=player_id)
        try:
            async with limit:
                response = await client.get(url, headers=_HEADERS)
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:
            logger.warning("ESPN games started failed for %s %s: %s", league, player_id, exc)
            return player_id, None
        started = games_started_from_athlete_stats(
            payload if isinstance(payload, dict) else {}
        )
        return player_id, started

    async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
        pairs = await asyncio.gather(
            *(one(client, player_id) for player_id in player_ids)
        )
    return {player_id: started for player_id, started in pairs if started is not None}
