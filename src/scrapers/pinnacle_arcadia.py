"""Guest Arcadia HTTP client shared by the Pinnacle league scrapers.

Chrome still opens the league matchups page and captures the guest headers.
Odds for each game then come from ``guest.api.arcadia.pinnacle.com``. A game
whose HTTP fetch fails is opened in Chrome instead. ``PINNACLE_HTTP=0`` keeps
the old all-Chrome path.
"""

from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from threading import Lock
from typing import Any, Callable
from urllib.parse import urlparse

import requests

_API = "https://guest.api.arcadia.pinnacle.com/0.1"
_SKIP_HEADERS = {
    "host",
    "content-length",
    "connection",
    "accept-encoding",
    "content-type",
}


@dataclass
class MatchupCapture:
    """Straight and related Arcadia arrays for one game, kept across log drains."""

    straight: list[dict[str, Any]] = field(default_factory=list)
    related: list[dict[str, Any]] = field(default_factory=list)

    @property
    def ready(self) -> bool:
        return bool(self.straight) and bool(self.related)


@dataclass
class CollectStats:
    """How ``collect_games`` fetched a slate."""

    mode: str
    http_ok: int
    http_fallback: int
    requests: int
    rate_limits: int
    latencies_s: list[float]
    parse_s: float


def remember_guest_headers(dest: dict[str, str], incoming: dict[Any, Any]) -> None:
    """Copy browser request headers that the guest API will accept again."""
    for key, value in (incoming or {}).items():
        if key is None or value is None:
            continue
        name = str(key).strip()
        lowered = name.lower()
        if not name or lowered.startswith(":") or lowered in _SKIP_HEADERS:
            continue
        dest[name] = str(value)


def absorb_matchup_bodies(
    state: MatchupCapture,
    finished: dict[str, str],
    matchup_id: str,
    load_body: Callable[[str], Any],
) -> None:
    """Fold newly finished performance-log bodies into ``state``.

    Chrome clears the performance log on every read, so a straight payload from
    an earlier poll has to stay put until the related payload arrives.
    """
    related_path = f"/matchups/{matchup_id}/related"
    straight_path = f"/matchups/{matchup_id}/markets/related/straight"
    for request_id, url in finished.items():
        path = urlparse(url).path.replace("//", "/")
        if f"/matchups/{matchup_id}/" not in path:
            continue
        data = load_body(request_id)
        if not isinstance(data, list):
            continue
        rows = [row for row in data if isinstance(row, dict)]
        if not rows:
            continue
        if straight_path in path:
            state.straight = rows
        elif related_path in path:
            state.related = rows


def latency_percentile(values: list[float], pct: float) -> float | None:
    """Linear percentile. Empty input returns None."""
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    rank = (len(ordered) - 1) * (pct / 100.0)
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    fraction = rank - low
    return ordered[low] * (1.0 - fraction) + ordered[high] * fraction


def _http_enabled() -> bool:
    return os.environ.get("PINNACLE_HTTP", "1").strip().lower() not in {
        "0",
        "false",
        "no",
    }


def _props(scraper: Any, straight: list[dict[str, Any]], related: list[dict[str, Any]]) -> list:
    method = getattr(scraper, "props_from_arcadia_arrays", None) or scraper.props_from_arrays
    return method(straight, related)


def _team_markets(
    scraper: Any,
    straight: list[dict[str, Any]],
    related: list[dict[str, Any]],
    matchup_id: str,
    participants: list[str],
) -> dict:
    method = (
        getattr(scraper, "team_markets_from_arcadia_arrays", None)
        or scraper.team_markets_from_arrays
    )
    return method(straight, related, matchup_id, participants)


def build_game_record(
    scraper: Any,
    *,
    game_url: str,
    current_url: str,
    matchup_id: str,
    slug: str | None,
    straight: list[dict[str, Any]],
    raw_markets: list[dict[str, Any]],
) -> dict[str, Any]:
    """One game snapshot from already-decoded Arcadia arrays."""
    label = slug.replace("-", " ").title().replace(" Vs ", " vs ") if slug else ""
    participants: list[str] = []
    start_time: str | None = None
    try:
        mid_int = int(matchup_id)
    except (TypeError, ValueError):
        mid_int = None
    if mid_int is not None:
        for market in raw_markets:
            if market.get("type") != "matchup":
                continue
            try:
                if int(market.get("id")) != mid_int:
                    continue
            except (TypeError, ValueError):
                continue
            ordered = sorted(
                [
                    part
                    for part in (market.get("participants") or [])
                    if isinstance(part, dict) and part.get("name")
                ],
                key=lambda part: (
                    0 if part.get("alignment") == "away" else 1,
                    part.get("order") if part.get("order") is not None else 99,
                ),
            )
            names = [str(part["name"]) for part in ordered]
            if len(names) >= 2:
                participants = names
                label = f"{names[0]} vs {names[1]}"
            started = market.get("startTime")
            if isinstance(started, str) and started:
                start_time = started
            break

    page = current_url or game_url
    try:
        stored_id: int | str | None = int(matchup_id)
    except (TypeError, ValueError):
        stored_id = matchup_id or None
    return {
        "matchup_id": stored_id,
        "source_url": page,
        "path": urlparse(page).path,
        "league": str(getattr(scraper, "league", "")).upper(),
        "start_time": start_time,
        "label": label,
        "participants": participants,
        "props": _props(scraper, straight, raw_markets),
        "team_markets": _team_markets(
            scraper, straight, raw_markets, str(matchup_id), participants
        ),
    }


def _fetch_json(headers: dict[str, str], url: str) -> tuple[int, Any]:
    response = requests.get(url, headers=headers, timeout=20)
    if response.status_code != 200:
        return response.status_code, None
    try:
        return 200, response.json()
    except ValueError:
        return response.status_code, None


def _pair_urls(matchup_id: str) -> tuple[str, str]:
    base = f"{_API}/matchups/{matchup_id}"
    return (
        f"{base}/markets/related/straight?brandId=0",
        f"{base}/related?brandId=0",
    )


def _build_driver(scraper: Any) -> Any:
    if hasattr(scraper, "_build_driver"):
        return scraper._build_driver(discovery=False)
    return scraper.build_driver(discovery=False)


def _quit_driver(driver: Any) -> None:
    quit_driver = getattr(driver, "quit", None)
    if callable(quit_driver):
        quit_driver()


def _browser_one(scraper: Any, url: str) -> dict[str, Any]:
    driver = _build_driver(scraper)
    try:
        if hasattr(scraper, "scrape_matchup_via_browser"):
            return scraper.scrape_matchup_via_browser(driver, url)
        return scraper.scrape_matchup(driver, url)
    finally:
        _quit_driver(driver)


def _browser_all(scraper: Any, urls: list[str]) -> list[dict[str, Any]]:
    workers = int(getattr(scraper, "parallel_workers", 1) or 1)
    if workers > 1 and hasattr(scraper, "_scrape_games_parallel"):
        return scraper._scrape_games_parallel(urls)
    if workers > 1 and hasattr(scraper, "scrape_parallel"):
        return scraper.scrape_parallel(urls)
    if hasattr(scraper, "_scrape_games_sequential"):
        return scraper._scrape_games_sequential(urls)
    return scraper.scrape_sequential(urls)


def _http_concurrency() -> int:
    try:
        return max(1, int(os.environ.get("PINNACLE_HTTP_CONCURRENCY", "8")))
    except ValueError:
        return 8


def _fetch_game(
    scraper: Any,
    url: str,
    matchup_id: str,
    slug: str | None,
    headers: dict[str, str],
    stats: CollectStats,
    lock: Lock,
) -> dict[str, Any] | None:
    straight_url, related_url = _pair_urls(matchup_id)
    started = time.perf_counter()
    straight_status, straight = _fetch_json(headers, straight_url)
    related_status, related = _fetch_json(headers, related_url)
    elapsed = time.perf_counter() - started
    with lock:
        stats.requests += 2
        stats.latencies_s.append(elapsed)
        if straight_status == 429 or related_status == 429:
            stats.rate_limits += 1
    if (
        straight_status == 200
        and related_status == 200
        and isinstance(straight, list)
        and isinstance(related, list)
        and straight
        and related
    ):
        parse_started = time.perf_counter()
        game = build_game_record(
            scraper,
            game_url=url,
            current_url=url,
            matchup_id=matchup_id,
            slug=slug,
            straight=straight,
            raw_markets=related,
        )
        with lock:
            stats.parse_s += time.perf_counter() - parse_started
            stats.http_ok += 1
        return game
    return None


def collect_games(
    scraper: Any,
    urls: list[str],
    *,
    guest_headers: dict[str, str],
    parse_url: Callable[[str], tuple[str | None, str | None]],
) -> tuple[list[dict[str, Any]], CollectStats]:
    """Fetch each game over HTTP, falling back to Chrome per game that misses."""
    stats = CollectStats("none", 0, 0, 0, 0, [], 0.0)
    if not urls:
        return [], stats
    if not _http_enabled() or not guest_headers:
        stats.mode = "browser"
        return _browser_all(scraper, urls), stats

    lock = Lock()
    ordered: list[dict[str, Any] | None] = [None] * len(urls)

    def _one(index: int, url: str) -> None:
        matchup_id, slug = parse_url(url)
        if not matchup_id:
            ordered[index] = {
                "matchup_id": None,
                "source_url": url,
                "slug": slug,
                "error": "no matchup id",
                "props": [],
                "team_markets": {},
                "league": str(getattr(scraper, "league", "")).upper(),
            }
            return
        ordered[index] = _fetch_game(
            scraper, url, matchup_id, slug, guest_headers, stats, lock
        )

    workers = min(_http_concurrency(), len(urls))
    if workers == 1:
        for index, url in enumerate(urls):
            _one(index, url)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_one, index, url) for index, url in enumerate(urls)]
            for future in futures:
                future.result()

    for index, url in enumerate(urls):
        if ordered[index] is not None:
            continue
        try:
            ordered[index] = _browser_one(scraper, url)
        except Exception as exc:
            matchup_id, slug = parse_url(url)
            ordered[index] = {
                "matchup_id": int(matchup_id) if matchup_id and str(matchup_id).isdigit() else None,
                "source_url": url,
                "slug": slug,
                "error": str(exc),
                "props": [],
                "team_markets": {},
                "league": str(getattr(scraper, "league", "")).upper(),
            }
        stats.http_fallback += 1

    stats.mode = "mixed" if stats.http_fallback else "http"
    return [game for game in ordered if game is not None], stats
