from __future__ import annotations

import asyncio
import logging
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

from app.domains.nfl.schemas_scoreboard import (
    GameStatus,
    NflGame,
    NflScoreboardDatesResponse,
    NflScoreboardResponse,
    NflTeam,
)

logger = logging.getLogger(__name__)
ET = ZoneInfo("America/New_York")

ESPN_URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
ESPN_TIMEOUT_SECONDS = 8.0

_cache: dict = {}
DATED_CACHE_TTL_SECONDS = 300
_date_cache: dict[str, dict] = {}
DATES_CACHE_TTL_SECONDS = 3600
_dates_cache: dict = {}
_refresh_lock: asyncio.Lock | None = None
_refresh_lock_loop: asyncio.AbstractEventLoop | None = None

_ESPN_NON_RESULT_LABELS = {
    "STATUS_POSTPONED": "Postponed",
    "STATUS_CANCELED": "Canceled",
    "STATUS_CANCELLED": "Canceled",
    "STATUS_SUSPENDED": "Suspended",
    "STATUS_DELAYED": "Delayed",
}

SLATE_ROLLOVER_HOUR_ET = 3


def _parse_start(start: str) -> datetime | None:
    raw = str(start or "").strip()
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ET)
    return parsed


def format_kickoff_label(start: str) -> str | None:
    parsed = _parse_start(start)
    if parsed is None:
        return None
    local = parsed.astimezone(ET)
    return f"{local.strftime('%I:%M %p').lstrip('0')} ET"


def _espn_status(
    status_block: dict,
    start: str,
    *,
    time_valid: object = None,
) -> tuple[GameStatus, str]:
    typ = status_block.get("type") or {}
    name = str(typ.get("name") or "").upper()
    state = str(typ.get("state") or "")
    short = str(typ.get("shortDetail") or typ.get("detail") or "")
    period = status_block.get("period")
    clock = str(status_block.get("displayClock") or "").strip()

    if name in _ESPN_NON_RESULT_LABELS:
        return "scheduled", _ESPN_NON_RESULT_LABELS[name]
    if typ.get("completed") or name == "STATUS_FINAL" or state == "post":
        if "OT" in short.upper() or "OVERTIME" in short.upper():
            return "final", short or "Final/OT"
        return "final", "Final"
    if "HALFTIME" in name or short.lower() == "halftime":
        return "halftime", "Halftime"
    if state == "in" or name == "STATUS_IN_PROGRESS":
        if isinstance(period, int) and period > 0 and clock:
            if period > 4:
                overtime = period - 4
                prefix = "OT" if overtime == 1 else f"{overtime}OT"
                return "live", f"{prefix} {clock}"
            return "live", f"Q{period} {clock}"
        return "live", short or "Live"
    # ESPN parks unannounced kickoffs at 05:00Z with timeValid false / TBD.
    if time_valid is False or short.strip().upper() == "TBD":
        return "scheduled", "TBD"
    return "scheduled", format_kickoff_label(start) or short or "Scheduled"


def _espn_team_record(competitor: dict) -> str | None:
    # Scoreboard uses `records`; the summary payload uses `record`.
    rows = competitor.get("records") or competitor.get("record") or []
    for rec in rows:
        if not isinstance(rec, dict):
            continue
        if rec.get("type") == "total" or str(rec.get("name") or "").lower() in {
            "total",
            "overall",
            "ytd",
        }:
            summary = rec.get("summary")
            if summary:
                return str(summary)
    for rec in rows:
        if isinstance(rec, dict) and rec.get("summary"):
            return str(rec["summary"])
    return None


def _espn_venue(comps: dict) -> tuple[str | None, str | None]:
    venue = comps.get("venue") or {}
    if not isinstance(venue, dict):
        return None, None
    name = venue.get("fullName") or venue.get("name")
    city = (
        (venue.get("address") or {}).get("city")
        if isinstance(venue.get("address"), dict)
        else None
    )
    return (str(name) if name else None, str(city) if city else None)


def _team_logo_from_espn(team: dict) -> str | None:
    logo = str(team.get("logo") or "").strip()
    return logo or None


def normalize_espn_scoreboard(payload: dict, *, date_et: str) -> list[NflGame]:
    games: list[NflGame] = []
    for event in payload.get("events") or []:
        comps = (event.get("competitions") or [{}])[0]
        teams = {c.get("homeAway"): c for c in (comps.get("competitors") or [])}
        away_c, home_c = teams.get("away") or {}, teams.get("home") or {}
        start = str(event.get("date") or "")
        status, label = _espn_status(
            event.get("status") or {},
            start,
            time_valid=comps.get("timeValid"),
        )
        venue, venue_city = _espn_venue(comps)

        def team(c: dict) -> NflTeam:
            t = c.get("team") or {}
            raw = c.get("score")
            score = int(raw) if raw not in (None, "") else None
            return NflTeam(
                abbrev=str(t.get("abbreviation") or "").strip().upper(),
                name=str(t.get("displayName") or ""),
                score=score if status != "scheduled" else None,
                record=_espn_team_record(c),
                logo_url=_team_logo_from_espn(t),
            )

        raw_id = str(event.get("id") or "").strip()
        games.append(
            NflGame(
                id=f"espn-{raw_id}" if raw_id else "espn-unknown",
                espn_event_id=raw_id or None,
                status=status,
                status_label=label,
                away=team(away_c),
                home=team(home_c),
                start_time_et=start,
                venue=venue,
                venue_city=venue_city,
            )
        )
    return games


MatchKey = tuple[str, str]


def _match_key(game: NflGame) -> MatchKey:
    return (game.away.abbrev, game.home.abbrev)


def slate_et_date(*, now: datetime | None = None) -> str:
    current = now.astimezone(ET) if now is not None else datetime.now(ET)
    if current.hour < SLATE_ROLLOVER_HOUR_ET:
        return (current.date() - timedelta(days=1)).isoformat()
    return current.date().isoformat()


def previous_et_date(date_et: str) -> str:
    return (date.fromisoformat(date_et) - timedelta(days=1)).isoformat()


def combine_with_overnight_carryover(
    today_games: list[NflGame],
    yesterday_games: list[NflGame],
) -> list[NflGame]:
    today_keys = {_match_key(g) for g in today_games}
    today_espn_ids = {g.espn_event_id for g in today_games if g.espn_event_id}
    carryover: list[NflGame] = []
    for game in yesterday_games:
        if game.status not in ("live", "halftime"):
            continue
        if _match_key(game) in today_keys:
            continue
        if game.espn_event_id and game.espn_event_id in today_espn_ids:
            continue
        carryover.append(game)
    return sorted(carryover + today_games, key=lambda g: g.start_time_et or g.id)


def cache_ttl_seconds(games: list[NflGame]) -> int:
    if any(g.status in ("live", "halftime") for g in games):
        return 30
    return 60


async def fetch_espn_scoreboard(date_et: str) -> dict:
    dates = date_et.replace("-", "")
    async with httpx.AsyncClient(timeout=ESPN_TIMEOUT_SECONDS) as client:
        r = await client.get(ESPN_URL, params={"dates": dates})
        r.raise_for_status()
        return r.json()


async def _games_for_date(date_et: str) -> tuple[list[NflGame], bool]:
    try:
        payload = await fetch_espn_scoreboard(date_et)
        games = normalize_espn_scoreboard(payload, date_et=date_et)
        return games, True
    except Exception as exc:
        logger.warning("ESPN NFL scoreboard failed (%s): %s", date_et, exc)
        return [], False


def _cache_valid_for_today() -> NflScoreboardResponse | None:
    cached = _cache.get("response")
    if cached is None:
        return None
    if _cache.get("date") != slate_et_date():
        return None
    return cached


def _fresh_cached_response() -> NflScoreboardResponse | None:
    cached = _cache_valid_for_today()
    if cached is None:
        return None
    if time.time() >= float(_cache.get("expires_at") or 0):
        return None
    return cached


def _refresh_lock_for_loop() -> asyncio.Lock:
    global _refresh_lock, _refresh_lock_loop
    loop = asyncio.get_running_loop()
    if _refresh_lock is None or _refresh_lock_loop is not loop:
        _refresh_lock = asyncio.Lock()
        _refresh_lock_loop = loop
    return _refresh_lock


async def get_scoreboard_for_date(date_et: str) -> NflScoreboardResponse:
    cached = _date_cache.get(date_et)
    if cached is not None and time.time() < float(cached.get("expires_at") or 0):
        return cached["response"]

    games, usable = await _games_for_date(date_et)
    if not usable:
        if cached is not None:
            return cached["response"]
        raise RuntimeError(f"No usable NFL scoreboard source for {date_et}")

    response = NflScoreboardResponse(
        date=date_et,
        games=games,
        fetched_at=datetime.now(tz=ET).isoformat(),
    )
    _date_cache[date_et] = {
        "response": response,
        "expires_at": time.time() + DATED_CACHE_TTL_SECONDS,
    }
    return response


async def get_today_scoreboard() -> NflScoreboardResponse:
    fresh = _fresh_cached_response()
    if fresh is not None:
        return fresh
    async with _refresh_lock_for_loop():
        fresh = _fresh_cached_response()
        if fresh is not None:
            return fresh
        return await _refresh_today_scoreboard()


async def _refresh_today_scoreboard() -> NflScoreboardResponse:
    now = time.time()
    date_et = slate_et_date()
    yesterday = previous_et_date(date_et)
    cached = _cache_valid_for_today()

    today_result, yesterday_result = await asyncio.gather(
        _games_for_date(date_et),
        _games_for_date(yesterday),
    )
    today_games, today_usable = today_result
    yesterday_games, yesterday_usable = yesterday_result

    if not today_usable:
        if cached is not None:
            return cached
        raise RuntimeError("No usable NFL scoreboard source")

    games = combine_with_overnight_carryover(
        today_games,
        yesterday_games if yesterday_usable else [],
    )
    response = NflScoreboardResponse(
        date=date_et,
        games=games,
        fetched_at=datetime.now(tz=ET).isoformat(),
    )
    _cache["response"] = response
    _cache["expires_at"] = now + cache_ttl_seconds(games)
    _cache["date"] = date_et
    return response


def _et_date_from_start(start: str) -> str | None:
    parsed = _parse_start(start)
    if parsed is None:
        return None
    return parsed.astimezone(ET).date().isoformat()


def dates_from_espn_events(payload: dict) -> list[str]:
    found: set[str] = set()
    for event in payload.get("events") or []:
        day = _et_date_from_start(str(event.get("date") or ""))
        if day:
            found.add(day)
    return sorted(found)


def _season_months(payload: dict) -> list[str]:
    league = (payload.get("leagues") or [{}])[0]
    season = league.get("season") or {}
    start = _parse_start(str(season.get("startDate") or ""))
    end = _parse_start(str(season.get("endDate") or ""))
    if start is None or end is None:
        today = datetime.now(ET).date()
        start_day = date(today.year if today.month >= 8 else today.year - 1, 8, 1)
        end_day = date(start_day.year + 1, 2, 20)
    else:
        start_day = start.astimezone(ET).date()
        end_day = end.astimezone(ET).date()
    months: list[str] = []
    cursor = date(start_day.year, start_day.month, 1)
    last = date(end_day.year, end_day.month, 1)
    while cursor <= last:
        months.append(f"{cursor.year}{cursor.month:02d}")
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)
    return months


async def fetch_espn_scoreboard_current() -> dict:
    async with httpx.AsyncClient(timeout=ESPN_TIMEOUT_SECONDS) as client:
        r = await client.get(ESPN_URL)
        r.raise_for_status()
        return r.json()


async def fetch_espn_scoreboard_month(year_month: str) -> dict:
    async with httpx.AsyncClient(timeout=ESPN_TIMEOUT_SECONDS) as client:
        r = await client.get(ESPN_URL, params={"dates": year_month})
        r.raise_for_status()
        return r.json()


async def get_scoreboard_dates() -> NflScoreboardDatesResponse:
    cached = _dates_cache.get("response")
    if cached is not None and time.time() < float(_dates_cache.get("expires_at") or 0):
        return cached

    current = await fetch_espn_scoreboard_current()
    months = _season_months(current)
    results = await asyncio.gather(
        *[fetch_espn_scoreboard_month(month) for month in months],
        return_exceptions=True,
    )
    dates: set[str] = set()
    successes = 0
    for month, result in zip(months, results, strict=True):
        if isinstance(result, Exception):
            logger.warning("ESPN NFL scoreboard month failed (%s): %s", month, result)
            continue
        if isinstance(result, BaseException):
            raise result
        successes += 1
        dates.update(dates_from_espn_events(result))
    if successes == 0:
        raise RuntimeError("No usable NFL scoreboard dates source")
    response = NflScoreboardDatesResponse(
        dates=sorted(dates),
        fetched_at=datetime.now(tz=ET).isoformat(),
    )
    if successes == len(months):
        _dates_cache["response"] = response
        _dates_cache["expires_at"] = time.time() + DATES_CACHE_TTL_SECONDS
    return response
