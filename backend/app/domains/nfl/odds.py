"""NFL matchup odds from scraper team snapshots, or from the odds API.

The odds API is the source when ``ODDS_PROPLINE_LEAGUES`` includes ``nfl``,
because those runs write no snapshot files.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import DATA_DIR, ODDS_PROPLINE_LEAGUES
from app.core.scraper_team_odds import load_api_team_odds, load_scraper_team_odds
from app.schemas.odds import WnbaOddsResponse

logger = logging.getLogger(__name__)

NflOddsResponse = WnbaOddsResponse

CACHE_TTL_SECONDS = 45.0
SNAPSHOT_ROOT: Path = DATA_DIR

_cache: dict[str, object] = {}


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


async def get_today_odds() -> NflOddsResponse:
    now = time.monotonic()
    cached = _cache.get("response")
    expires_at = float(_cache.get("expires_at") or 0)
    if isinstance(cached, NflOddsResponse) and now < expires_at:
        return cached

    try:
        if "nfl" in ODDS_PROPLINE_LEAGUES:
            boards = await asyncio.to_thread(load_api_team_odds, "nfl")
        else:
            boards = load_scraper_team_odds("nfl", root=SNAPSHOT_ROOT)
        sportsbook = boards[0].sportsbook if boards and boards[0].sportsbook else ""
        response = NflOddsResponse(
            as_of=_utcnow_iso(),
            sportsbook=sportsbook,
            games=boards,
            book_boards=boards,
            error=None,
        )
        _cache["response"] = response
        _cache["expires_at"] = now + CACHE_TTL_SECONDS
        return response
    except Exception as exc:
        logger.warning("NFL scraper odds unavailable: %s", exc)
        if isinstance(cached, NflOddsResponse):
            return NflOddsResponse(
                as_of=cached.as_of,
                sportsbook=cached.sportsbook,
                games=cached.games,
                book_boards=cached.book_boards,
                error=str(exc),
            )
        return NflOddsResponse(
            as_of=_utcnow_iso(),
            sportsbook="",
            games=[],
            book_boards=[],
            error=str(exc),
        )
