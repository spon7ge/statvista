"""ESPN headshots for tennis prop rows.

Search is by the book name. The athlete record includes a portrait only when
ESPN has one, so a miss stays empty instead of pointing at a broken image.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Iterable
from typing import Any
from urllib.parse import urlencode, urlparse

import httpx

from app.domains.betting.player_match_keys import match_player_key

logger = logging.getLogger(__name__)

SEARCH_URL = "https://site.web.api.espn.com/apis/common/v3/search"
ATHLETE_URL = "https://sports.core.api.espn.com/v2/sports/tennis/athletes/{athlete_id}"
_HEADSHOT_HOST = "a.espncdn.com"
_TTL_SECONDS = 6 * 60 * 60
_TIMEOUT_SECONDS = 8.0
_CONCURRENCY = 6
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.espn.com/tennis/",
}

FetchJson = Callable[[str], Awaitable[Any]]
_cache: dict[str, tuple[float, str | None]] = {}


def clear_tennis_headshot_cache() -> None:
    _cache.clear()


def tennis_athlete_id(name: str, payload: Any) -> str | None:
    """ESPN id for an exact tennis name. A different sport or a partial name is not a match."""
    wanted = match_player_key(name)
    if not wanted or not isinstance(payload, dict):
        return None
    items = payload.get("items")
    if not isinstance(items, list):
        return None
    for item in items:
        if not isinstance(item, dict):
            continue
        if str(item.get("sport") or "").lower() != "tennis":
            continue
        if str(item.get("type") or "player").lower() != "player":
            continue
        if match_player_key(str(item.get("displayName") or "")) != wanted:
            continue
        athlete_id = str(item.get("id") or "").strip()
        if athlete_id.isdigit():
            return athlete_id
    return None


def headshot_href(payload: Any) -> str | None:
    """Portrait URL, only when it is the tennis CDN file."""
    if not isinstance(payload, dict):
        return None
    headshot = payload.get("headshot")
    if not isinstance(headshot, dict):
        return None
    href = str(headshot.get("href") or "").strip()
    parsed = urlparse(href)
    if parsed.scheme != "https" or parsed.netloc != _HEADSHOT_HOST:
        return None
    if "/headshots/tennis/players/" not in parsed.path:
        return None
    return href


def _search_url(name: str) -> str:
    return f"{SEARCH_URL}?{urlencode({'query': name, 'limit': 5, 'type': 'player'})}"


async def _default_fetch(client: httpx.AsyncClient, url: str) -> Any:
    response = await client.get(url)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError("ESPN tennis response was not an object")
    return data


async def headshots_by_player(
    names: Iterable[str],
    *,
    fetch_json: FetchJson | None = None,
) -> dict[str, str | None]:
    """Map a player key to an ESPN headshot. Missing portraits are omitted."""
    now = time.monotonic()
    found: dict[str, str | None] = {}
    pending: list[tuple[str, str]] = []
    seen: set[str] = set()
    for name in names:
        key = match_player_key(name)
        display = str(name or "").strip()
        if not key or not display or key in seen:
            continue
        seen.add(key)
        cached = _cache.get(key)
        if cached is not None and cached[0] > now:
            if cached[1]:
                found[key] = cached[1]
            continue
        pending.append((key, display))

    if not pending:
        return found

    if fetch_json is None:
        async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS, headers=_HEADERS) as client:

            async def fetch(url: str) -> Any:
                return await _default_fetch(client, url)

            pairs = await _fetch_pending(pending, fetch)
    else:
        pairs = await _fetch_pending(pending, fetch_json)

    for key, href in pairs:
        if href:
            found[key] = href
    return found


async def _fetch_pending(
    pending: list[tuple[str, str]],
    fetch_json: FetchJson,
) -> list[tuple[str, str | None]]:
    limit = asyncio.Semaphore(_CONCURRENCY)

    async def one(key: str, name: str) -> tuple[str, str | None]:
        async with limit:
            try:
                search = await fetch_json(_search_url(name))
                athlete_id = tennis_athlete_id(name, search)
                href = None
                if athlete_id is not None:
                    athlete = await fetch_json(ATHLETE_URL.format(athlete_id=athlete_id))
                    href = headshot_href(athlete)
            except Exception:
                logger.warning("tennis headshot lookup failed for %s", key, exc_info=True)
                return key, None
        _cache[key] = (time.monotonic() + _TTL_SECONDS, href)
        return key, href

    return list(await asyncio.gather(*(one(key, name) for key, name in pending)))
