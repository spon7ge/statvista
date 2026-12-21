# NFL Games Slate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `/nfl/matchups` with Live now / Rest of the slate scores, and date arrows that land only on dates with NFL games.

**Architecture:** Backend reads ESPN NFL scoreboard into the same JSON shape as NBA. A dates endpoint lists ET days that actually have games. The frontend reuses the existing Games chrome and matchup cards, skips empty dates, and opens the next game date when today has none. Cards stay unlinkable; odds and NFL game detail stay out of scope.

**Tech Stack:** FastAPI, Pydantic, pytest, httpx, React, React Query, Vitest.

## Global Constraints

- Route is `/nfl/matchups`.
- NFL joins the Games league pills after NBA. Tennis stays Props-only.
- From `/nfl/prop_picks`, the sidebar Games link goes to `/nfl/matchups`.
- One game date is shown at a time. Previous and next skip dates with no games.
- The date label shows the selected game date, for example `Thu, Dec 24`. When the selected date is today, the label is `Today`.
- Default date when `?date=` is missing or invalid: today if today has games; otherwise the next later date that has games; after the last game date of the season, the last game date.
- `?date=` may select any date that has games, including past dates.
- A `?date=` value that is a real calendar day with no NFL games is replaced with the default date above.
- This slice shows scores and status only. Cards are not links. Odds and an NFL game page are out of scope.
- Game dates come from ESPN events, not a hardcoded Thursday/Sunday/Monday list.
- Preseason, regular season, and playoffs are included.
- Tests first. Do not commit unless the user asks.

## File map

- Create: `backend/app/domains/nfl/schemas_scoreboard.py` — NFL scoreboard and dates response models.
- Create: `backend/app/domains/nfl/scoreboard.py` — ESPN fetch, normalize, cache, today carryover, date list.
- Create: `backend/tests/fixtures/espn_nfl_scoreboard.json` — live-game fixture.
- Create: `backend/tests/test_nfl_scoreboard_normalize.py`
- Create: `backend/tests/test_nfl_scoreboard_dates.py`
- Create: `backend/tests/test_nfl_scoreboard_route.py`
- Modify: `backend/app/domains/nfl/routes.py` — scoreboard routes.
- Modify: `backend/app/openapi_export.py` — require NFL scoreboard paths.
- Modify: `backend/tests/test_api_router.py` — assert NFL scoreboard routes exist.
- Modify: `frontend/openapi.json`, `frontend/src/shared/lib/api.schema.d.ts` — generated.
- Modify: `frontend/src/shared/lib/types.ts` — add `nfl` to `HomeLeague`.
- Modify: `frontend/src/shared/lib/gameDetailHref.ts` — NFL returns null.
- Modify: `frontend/src/shared/lib/api.ts` — NFL scoreboard fetch helpers.
- Create: `frontend/src/shared/lib/nflGameDates.ts` — default date and arrow helpers.
- Create: `frontend/src/shared/lib/nflGameDates.test.ts`
- Create: `frontend/src/features/nfl/hooks/useNflScoreboard.ts`
- Create: `frontend/src/features/nfl/hooks/useNflGameDates.ts`
- Modify: `frontend/src/features/home/lib/appNav.ts` and `appNav.test.ts`
- Modify: `frontend/src/features/basketball/league/MatchupsHeader.test.tsx`
- Modify: `frontend/src/features/basketball/league/MatchupsPanel.tsx` — optional date label formatter.
- Modify: `frontend/src/pages/LeagueMatchupsPage.tsx` and `LeagueMatchupsPage.test.tsx`
- Modify: `frontend/src/app/AppRouter.tsx` and `AppRouter.test.tsx`
- Modify: `frontend/src/shared/lib/gameDetailHref.test.ts`

---

### Task 1: Normalize ESPN NFL scoreboard payloads

**Files:**
- Create: `backend/app/domains/nfl/schemas_scoreboard.py`
- Create: `backend/app/domains/nfl/scoreboard.py`
- Create: `backend/tests/fixtures/espn_nfl_scoreboard.json`
- Create: `backend/tests/test_nfl_scoreboard_normalize.py`

**Interfaces:**
- Consumes: ESPN NFL scoreboard JSON
- Produces: `normalize_espn_scoreboard(payload, date_et=...) -> list[NflGame]`; `NflGame.league == "nfl"`; status labels from the spec

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/fixtures/espn_nfl_scoreboard.json`:

```json
{
  "events": [
    {
      "id": "401772001",
      "date": "2026-12-20T18:00Z",
      "competitions": [
        {
          "venue": {
            "fullName": "Highmark Stadium",
            "address": { "city": "Orchard Park" }
          },
          "competitors": [
            {
              "homeAway": "home",
              "score": "17",
              "records": [{ "type": "total", "summary": "10-4" }],
              "team": {
                "abbreviation": "BUF",
                "displayName": "Buffalo Bills",
                "logo": "https://a.espncdn.com/i/teamlogos/nfl/500/buf.png"
              }
            },
            {
              "homeAway": "away",
              "score": "14",
              "records": [{ "type": "total", "summary": "9-5" }],
              "team": {
                "abbreviation": "CHI",
                "displayName": "Chicago Bears",
                "logo": "https://a.espncdn.com/i/teamlogos/nfl/500/chi.png"
              }
            }
          ]
        }
      ],
      "status": {
        "type": {
          "state": "in",
          "completed": false,
          "name": "STATUS_IN_PROGRESS",
          "shortDetail": "8:21 - 2nd",
          "detail": "8:21 - 2nd Quarter"
        },
        "period": 2,
        "displayClock": "8:21"
      }
    }
  ]
}
```

Create `backend/tests/test_nfl_scoreboard_normalize.py`:

```python
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.domains.nfl.schemas_scoreboard import NflGame, NflTeam
from app.domains.nfl.scoreboard import (
    combine_with_overnight_carryover,
    format_kickoff_label,
    normalize_espn_scoreboard,
    slate_et_date,
)

ET = ZoneInfo("America/New_York")
FIXTURES = Path(__file__).parent / "fixtures"


def test_normalize_espn_sets_league_venue_records_logos_and_live_label():
    payload = json.loads((FIXTURES / "espn_nfl_scoreboard.json").read_text())
    g = normalize_espn_scoreboard(payload, date_et="2026-12-20")[0]
    assert g.league == "nfl"
    assert g.espn_event_id == "401772001"
    assert g.id == "espn-401772001"
    assert g.status == "live"
    assert g.status_label == "Q2 8:21"
    assert g.venue == "Highmark Stadium"
    assert g.venue_city == "Orchard Park"
    assert g.away.abbrev == "CHI"
    assert g.away.record == "9-5"
    assert g.home.abbrev == "BUF"
    assert g.home.logo_url.endswith("/buf.png")
    assert g.away.score == 14
    assert g.home.score == 17


def test_normalize_espn_hides_scheduled_scores_and_uses_kickoff_label():
    payload = {
        "events": [
            {
                "id": "2",
                "date": "2026-12-25T18:00Z",
                "competitions": [
                    {
                        "competitors": [
                            {
                                "homeAway": "home",
                                "score": "0",
                                "team": {
                                    "abbreviation": "DEN",
                                    "displayName": "Denver Broncos",
                                },
                            },
                            {
                                "homeAway": "away",
                                "score": "0",
                                "team": {
                                    "abbreviation": "BUF",
                                    "displayName": "Buffalo Bills",
                                },
                            },
                        ]
                    }
                ],
                "status": {
                    "type": {
                        "state": "pre",
                        "completed": False,
                        "name": "STATUS_SCHEDULED",
                    }
                },
            }
        ]
    }
    g = normalize_espn_scoreboard(payload, date_et="2026-12-25")[0]
    assert g.status == "scheduled"
    assert g.status_label == "1:00 PM ET"
    assert g.away.score is None
    assert g.home.score is None


def test_normalize_espn_final_ot_and_postponed():
    final_ot = {
        "events": [
            {
                "id": "3",
                "date": "2026-12-20T18:00Z",
                "competitions": [
                    {
                        "competitors": [
                            {
                                "homeAway": "home",
                                "score": "27",
                                "team": {
                                    "abbreviation": "PHI",
                                    "displayName": "Philadelphia Eagles",
                                },
                            },
                            {
                                "homeAway": "away",
                                "score": "24",
                                "team": {
                                    "abbreviation": "SEA",
                                    "displayName": "Seattle Seahawks",
                                },
                            },
                        ]
                    }
                ],
                "status": {
                    "type": {
                        "state": "post",
                        "completed": True,
                        "name": "STATUS_FINAL",
                        "shortDetail": "Final/OT",
                    }
                },
            }
        ]
    }
    g = normalize_espn_scoreboard(final_ot, date_et="2026-12-20")[0]
    assert g.status == "final"
    assert g.status_label == "Final/OT"

    postponed = {
        "events": [
            {
                "id": "4",
                "date": "2026-12-20T18:00Z",
                "competitions": [
                    {
                        "competitors": [
                            {
                                "homeAway": "home",
                                "score": "0",
                                "team": {
                                    "abbreviation": "NYG",
                                    "displayName": "New York Giants",
                                },
                            },
                            {
                                "homeAway": "away",
                                "score": "0",
                                "team": {
                                    "abbreviation": "DAL",
                                    "displayName": "Dallas Cowboys",
                                },
                            },
                        ]
                    }
                ],
                "status": {
                    "type": {
                        "state": "post",
                        "completed": False,
                        "name": "STATUS_POSTPONED",
                        "shortDetail": "Postponed",
                    }
                },
            }
        ]
    }
    p = normalize_espn_scoreboard(postponed, date_et="2026-12-20")[0]
    assert p.status == "scheduled"
    assert p.status_label == "Postponed"
    assert p.away.score is None


def test_combine_with_overnight_carryover_keeps_live_yesterday():
    today = [
        NflGame(
            id="espn-2",
            espn_event_id="2",
            status="scheduled",
            status_label="1:00 PM ET",
            away=NflTeam(abbrev="NYJ", name="New York Jets"),
            home=NflTeam(abbrev="MIA", name="Miami Dolphins"),
            start_time_et="2026-12-21T18:00:00Z",
        )
    ]
    yesterday = [
        NflGame(
            id="espn-1",
            espn_event_id="1",
            status="live",
            status_label="Q4 1:12",
            away=NflTeam(abbrev="LAR", name="Los Angeles Rams", score=20),
            home=NflTeam(abbrev="SEA", name="Seattle Seahawks", score=17),
            start_time_et="2026-12-21T01:20:00Z",
        )
    ]
    merged = combine_with_overnight_carryover(today, yesterday)
    assert [g.espn_event_id for g in merged] == ["1", "2"]


def test_slate_et_date_lags_until_3am():
    assert slate_et_date(now=datetime(2026, 12, 21, 2, 30, tzinfo=ET)) == "2026-12-20"
    assert slate_et_date(now=datetime(2026, 12, 21, 3, 0, tzinfo=ET)) == "2026-12-21"


def test_format_kickoff_label():
    assert format_kickoff_label("2026-12-20T18:00:00Z") == "1:00 PM ET"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=backend python -m pytest backend/tests/test_nfl_scoreboard_normalize.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'app.domains.nfl.scoreboard'` or missing schema import.

- [ ] **Step 3: Write the schema and normalizer**

Create `backend/app/domains/nfl/schemas_scoreboard.py`:

```python
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

GameStatus = Literal["scheduled", "live", "halftime", "final"]

_RESPONSE_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)


class NflTeam(BaseModel):
    model_config = _RESPONSE_CONFIG

    abbrev: str
    name: str
    score: int | None = None
    record: str | None = None
    logo_url: str | None = None


class NflGame(BaseModel):
    model_config = _RESPONSE_CONFIG

    id: str
    espn_event_id: str | None = None
    league: Literal["nfl"] = "nfl"
    status: GameStatus
    status_label: str
    away: NflTeam
    home: NflTeam
    start_time_et: str
    venue: str | None = None
    venue_city: str | None = None


class NflScoreboardResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    date: str = Field(description="YYYY-MM-DD in America/New_York")
    games: list[NflGame]
    fetched_at: str


class NflScoreboardDatesResponse(BaseModel):
    model_config = _RESPONSE_CONFIG

    dates: list[str]
    fetched_at: str
```

Create `backend/app/domains/nfl/scoreboard.py`:

```python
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


def _espn_status(status_block: dict, start: str) -> tuple[GameStatus, str]:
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
            return "live", f"Q{period} {clock}"
        return "live", short or "Live"
    return "scheduled", format_kickoff_label(start) or short or "Scheduled"


def _espn_team_record(competitor: dict) -> str | None:
    for rec in competitor.get("records") or []:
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
    for rec in competitor.get("records") or []:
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
        status, label = _espn_status(event.get("status") or {}, start)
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
```

Leave date-list functions for Task 2.

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=backend python -m pytest backend/tests/test_nfl_scoreboard_normalize.py -v`

Expected: PASS

---

### Task 2: Build the NFL game-date list from ESPN

**Files:**
- Modify: `backend/app/domains/nfl/scoreboard.py`
- Create: `backend/tests/test_nfl_scoreboard_dates.py`

**Interfaces:**
- Consumes: `fetch_espn_scoreboard(date_et)`, ESPN month scoreboard `dates=YYYYMM`, ESPN season window
- Produces: `dates_from_espn_events(payload) -> list[str]`; `get_scoreboard_dates() -> NflScoreboardDatesResponse`

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_nfl_scoreboard_dates.py`:

```python
from __future__ import annotations

from unittest.mock import patch

import pytest

from app.domains.nfl import scoreboard as svc
from app.domains.nfl.scoreboard import dates_from_espn_events, get_scoreboard_dates


@pytest.fixture(autouse=True)
def clear_dates_cache():
    svc._dates_cache.clear()
    yield
    svc._dates_cache.clear()


def test_dates_from_espn_events_uses_et_calendar_days_and_skips_empty():
    payload = {
        "events": [
            {"id": "1", "date": "2026-12-19T21:00Z"},  # Saturday 4:00 PM ET
            {"id": "2", "date": "2026-12-20T18:00Z"},  # Sunday 1:00 PM ET
            {"id": "3", "date": "2026-12-25T18:00Z"},  # Friday 1:00 PM ET
            {"id": "4", "date": "2026-11-26T01:20Z"},  # Wednesday 8:20 PM ET on Nov 25
        ]
    }
    assert dates_from_espn_events(payload) == [
        "2026-11-25",
        "2026-12-19",
        "2026-12-20",
        "2026-12-25",
    ]


@pytest.mark.asyncio
async def test_get_scoreboard_dates_unions_month_payloads():
    season = {
        "leagues": [
            {
                "season": {
                    "startDate": "2026-12-01T07:00Z",
                    "endDate": "2027-01-05T07:59Z",
                }
            }
        ],
        "events": [],
    }
    december = {
        "events": [
            {"id": "1", "date": "2026-12-19T21:00Z"},
            {"id": "2", "date": "2026-12-20T18:00Z"},
        ]
    }
    january = {"events": [{"id": "3", "date": "2027-01-03T18:00Z"}]}

    async def fake_month(year_month: str):
        return {"202612": december, "202701": january}[year_month]

    async def fake_current():
        return season

    with (
        patch.object(svc, "fetch_espn_scoreboard_current", side_effect=fake_current),
        patch.object(svc, "fetch_espn_scoreboard_month", side_effect=fake_month),
    ):
        result = await get_scoreboard_dates()

    assert result.dates == ["2026-12-19", "2026-12-20", "2027-01-03"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=backend python -m pytest backend/tests/test_nfl_scoreboard_dates.py -v`

Expected: FAIL with `dates_from_espn_events` not defined.

- [ ] **Step 3: Implement date-list helpers**

Add to `backend/app/domains/nfl/scoreboard.py`:

```python
DATES_CACHE_TTL_SECONDS = 3600
_dates_cache: dict = {}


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
    payloads = await asyncio.gather(
        *[fetch_espn_scoreboard_month(month) for month in months]
    )
    dates: set[str] = set()
    for payload in payloads:
        dates.update(dates_from_espn_events(payload))
    response = NflScoreboardDatesResponse(
        dates=sorted(dates),
        fetched_at=datetime.now(tz=ET).isoformat(),
    )
    _dates_cache["response"] = response
    _dates_cache["expires_at"] = time.time() + DATES_CACHE_TTL_SECONDS
    return response
```

Import `NflScoreboardDatesResponse`. If every month fetch fails, raise `RuntimeError("No usable NFL scoreboard dates source")`. If some months fail, keep the dates that succeeded and log a warning.

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=backend python -m pytest backend/tests/test_nfl_scoreboard_dates.py backend/tests/test_nfl_scoreboard_normalize.py -v`

Expected: PASS

---

### Task 3: Expose NFL scoreboard routes

**Files:**
- Modify: `backend/app/domains/nfl/routes.py`
- Modify: `backend/app/openapi_export.py`
- Modify: `backend/tests/test_api_router.py`
- Create: `backend/tests/test_nfl_scoreboard_route.py`

**Interfaces:**
- Consumes: `get_today_scoreboard`, `get_scoreboard_for_date`, `get_scoreboard_dates`
- Produces: `GET /api/nfl/scoreboard/today`, `GET /api/nfl/scoreboard?date=`, `GET /api/nfl/scoreboard/dates`

- [ ] **Step 1: Write the failing route tests**

Create `backend/tests/test_nfl_scoreboard_route.py`:

```python
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.domains.nfl import scoreboard as svc
from app.domains.nfl.schemas_scoreboard import NflScoreboardDatesResponse

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def clear_cache():
    svc._cache.clear()
    svc._date_cache.clear()
    svc._dates_cache.clear()
    yield
    svc._cache.clear()
    svc._date_cache.clear()
    svc._dates_cache.clear()


def test_scoreboard_today_returns_no_store_and_nfl_games():
    espn = json.loads((FIXTURES / "espn_nfl_scoreboard.json").read_text())

    async def fake_fetch(date_et: str):
        return espn

    with patch.object(svc, "fetch_espn_scoreboard", side_effect=fake_fetch):
        client = TestClient(app)
        res = client.get("/api/nfl/scoreboard/today")
    assert res.status_code == 200
    assert res.headers.get("cache-control") == "no-store"
    body = res.json()
    assert body["date"]
    assert body["games"][0]["league"] == "nfl"


def test_scoreboard_by_date_returns_requested_date():
    espn = json.loads((FIXTURES / "espn_nfl_scoreboard.json").read_text())

    async def fake_fetch(date_et: str):
        return espn

    with patch.object(svc, "fetch_espn_scoreboard", side_effect=fake_fetch):
        client = TestClient(app)
        res = client.get("/api/nfl/scoreboard?date=2026-12-20")
    assert res.status_code == 200
    assert res.json()["date"] == "2026-12-20"


def test_scoreboard_by_date_rejects_bad_date():
    client = TestClient(app)
    res = client.get("/api/nfl/scoreboard?date=not-a-date")
    assert res.status_code == 422


def test_scoreboard_dates_returns_game_days():
    async def fake_dates():
        return NflScoreboardDatesResponse(
            dates=["2026-12-19", "2026-12-20"],
            fetched_at="2026-12-20T12:00:00-05:00",
        )

    with patch.object(svc, "get_scoreboard_dates", side_effect=fake_dates):
        client = TestClient(app)
        res = client.get("/api/nfl/scoreboard/dates")
    assert res.status_code == 200
    assert res.headers.get("cache-control") == "no-store"
    assert res.json()["dates"] == ["2026-12-19", "2026-12-20"]


def test_scoreboard_today_502_when_upstream_fails_with_empty_cache():
    async def boom(date_et: str):
        raise RuntimeError("upstream down")

    with patch.object(svc, "fetch_espn_scoreboard", side_effect=boom):
        client = TestClient(app)
        res = client.get("/api/nfl/scoreboard/today")
    assert res.status_code == 502
    assert res.headers.get("cache-control") == "no-store"
```

Add to `backend/tests/test_api_router.py`:

```python
    assert "/api/nfl/scoreboard/today" in route_paths
    assert "/api/nfl/scoreboard" in route_paths
    assert "/api/nfl/scoreboard/dates" in route_paths
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH=backend python -m pytest backend/tests/test_nfl_scoreboard_route.py backend/tests/test_api_router.py -v`

Expected: FAIL with 404 on `/api/nfl/scoreboard/today`.

- [ ] **Step 3: Add the routes and OpenAPI requirements**

In `backend/app/domains/nfl/routes.py`, keep the props route and add:

```python
from app.domains.nfl.schemas_scoreboard import (
    NflScoreboardDatesResponse,
    NflScoreboardResponse,
)
from app.domains.nfl.scoreboard import (
    get_scoreboard_dates,
    get_scoreboard_for_date,
    get_today_scoreboard,
)

@router.get("/nfl/scoreboard/dates", response_model=NflScoreboardDatesResponse)
async def nfl_scoreboard_dates(response: Response) -> NflScoreboardDatesResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_scoreboard_dates()
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("NFL scoreboard dates unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NFL scoreboard is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get("/nfl/scoreboard", response_model=NflScoreboardResponse)
async def nfl_scoreboard_by_date(
    response: Response,
    date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> NflScoreboardResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_scoreboard_for_date(date)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("NFL scoreboard unavailable for %s: %s", date, exc)
        raise HTTPException(
            status_code=502,
            detail="NFL scoreboard is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc


@router.get("/nfl/scoreboard/today", response_model=NflScoreboardResponse)
async def nfl_scoreboard_today(response: Response) -> NflScoreboardResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_today_scoreboard()
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("NFL scoreboard unavailable: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="NFL scoreboard is temporarily unavailable",
            headers=_NO_STORE,
        ) from exc
```

Register `/nfl/scoreboard/dates` and `/nfl/scoreboard/today` before `/nfl/scoreboard` so FastAPI does not treat `dates` or `today` as a query. Add `import logging` and `logger = logging.getLogger(__name__)`.

In `backend/app/openapi_export.py`:

```python
REQUIRED_NFL_PATHS = (
    "/api/nfl/props/board",
    "/api/nfl/scoreboard/today",
    "/api/nfl/scoreboard",
    "/api/nfl/scoreboard/dates",
)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=backend python -m pytest backend/tests/test_nfl_scoreboard_route.py backend/tests/test_api_router.py backend/tests/test_export_openapi.py -v`

Expected: PASS

- [ ] **Step 5: Export OpenAPI for the frontend**

Run:

```bash
PYTHONPATH=backend python scripts/export_openapi.py
cd frontend && npm run generate:api
```

Expected: `frontend/openapi.json` and `frontend/src/shared/lib/api.schema.d.ts` include `NflScoreboardResponse` and `NflScoreboardDatesResponse`.

---

### Task 4: Frontend types, hrefs, and NFL scoreboard fetches

**Files:**
- Modify: `frontend/src/shared/lib/types.ts`
- Modify: `frontend/src/shared/lib/gameDetailHref.ts`
- Modify: `frontend/src/shared/lib/gameDetailHref.test.ts`
- Modify: `frontend/src/shared/lib/api.ts`
- Modify: `frontend/src/shared/lib/api.scoreboardDate.test.ts`

**Interfaces:**
- Consumes: generated `NflScoreboardResponse`, `NflScoreboardDatesResponse`
- Produces: `HomeLeague` includes `"nfl"`; `gameDetailHref` returns `null` for NFL; `fetchNflScoreboard`, `fetchNflScoreboardByDate`, `fetchNflScoreboardDates`

- [ ] **Step 1: Write the failing tests**

Add to `frontend/src/shared/lib/gameDetailHref.test.ts`:

```ts
  it("returns null for NFL even when espnEventId is set", () => {
    expect(
      gameDetailHref({
        league: "nfl",
        espnEventId: "401772001",
        mlbGamePk: null,
      }),
    ).toBeNull();
  });
```

Add to `frontend/src/shared/lib/api.scoreboardDate.test.ts`:

```ts
describe("fetchNflScoreboardByDate", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ date: "2026-12-20", games: [], fetched_at: "" }),
      }),
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it("calls /api/nfl/scoreboard?date=", async () => {
    const { fetchNflScoreboardByDate } = await import("./api");
    await fetchNflScoreboardByDate("2026-12-20");
    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/nfl/scoreboard?date=2026-12-20"),
      expect.any(Object),
    );
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- src/shared/lib/gameDetailHref.test.ts src/shared/lib/api.scoreboardDate.test.ts`

Expected: FAIL because `league: "nfl"` is not assignable and `fetchNflScoreboardByDate` is missing.

- [ ] **Step 3: Implement types, href, and fetch helpers**

In `frontend/src/shared/lib/types.ts`:

```ts
export type HomeLeague = "nba" | "wnba" | "mlb" | "nfl";
```

Keep `LeagueSlug = HomeLeague`.

In `frontend/src/shared/lib/gameDetailHref.ts`, before the WNBA fallback:

```ts
  if (game.league === "nfl") {
    return null;
  }
```

In `frontend/src/shared/lib/api.ts`:

```ts
export type NflScoreboardResponse = Schemas["NflScoreboardResponse"];
export type NflScoreboardDatesResponse = Schemas["NflScoreboardDatesResponse"];

export async function fetchNflScoreboard(): Promise<NflScoreboardResponse> {
  const res = await fetch(`${API_BASE}/api/nfl/scoreboard/today`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Scoreboard request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNflScoreboardByDate(
  dateEt: string,
): Promise<NflScoreboardResponse> {
  const res = await fetch(
    `${API_BASE}/api/nfl/scoreboard?date=${encodeURIComponent(dateEt)}`,
    { headers: { Accept: "application/json" }, cache: "no-store" },
  );
  if (!res.ok) {
    throw new Error(`Scoreboard request failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchNflScoreboardDates(): Promise<NflScoreboardDatesResponse> {
  const res = await fetch(`${API_BASE}/api/nfl/scoreboard/dates`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Scoreboard dates request failed: ${res.status}`);
  }
  return res.json();
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- src/shared/lib/gameDetailHref.test.ts src/shared/lib/api.scoreboardDate.test.ts`

Expected: PASS

---

### Task 5: NFL default date and arrow helpers

**Files:**
- Create: `frontend/src/shared/lib/nflGameDates.ts`
- Create: `frontend/src/shared/lib/nflGameDates.test.ts`
- Modify: `frontend/src/shared/lib/matchupSlateDate.ts` only if a weekday label helper belongs there; otherwise keep NFL labels in `nflGameDates.ts`

**Interfaces:**
- Consumes: sorted `dates: string[]`, `today: string`, optional `requested: string | null`
- Produces: `defaultNflGameDate`, `resolveNflGameDate`, `shiftNflGameDate`, `formatNflMatchupNavLabel`

- [ ] **Step 1: Write the failing tests**

Create `frontend/src/shared/lib/nflGameDates.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import {
  defaultNflGameDate,
  formatNflMatchupNavLabel,
  resolveNflGameDate,
  shiftNflGameDate,
} from "./nflGameDates";

const dates = [
  "2026-12-17",
  "2026-12-19",
  "2026-12-20",
  "2026-12-21",
  "2026-12-24",
];

describe("defaultNflGameDate", () => {
  it("uses today when today has games", () => {
    expect(defaultNflGameDate("2026-12-20", dates)).toBe("2026-12-20");
  });

  it("jumps from Tuesday to Thursday when Thursday has a game", () => {
    expect(defaultNflGameDate("2026-12-22", dates)).toBe("2026-12-24");
  });

  it("jumps from Tuesday to Sunday when the week has no Thursday game", () => {
    expect(defaultNflGameDate("2026-12-22", ["2026-12-20", "2026-12-27"])).toBe(
      "2026-12-27",
    );
  });

  it("stays on the last game date after the season", () => {
    expect(defaultNflGameDate("2027-02-16", dates)).toBe("2026-12-24");
  });
});

describe("resolveNflGameDate", () => {
  it("keeps a requested date that has games", () => {
    expect(resolveNflGameDate("2026-12-19", "2026-12-20", dates)).toBe(
      "2026-12-19",
    );
  });

  it("replaces a requested empty day with the default date", () => {
    expect(resolveNflGameDate("2026-12-22", "2026-12-22", dates)).toBe(
      "2026-12-24",
    );
  });
});

describe("shiftNflGameDate", () => {
  it("skips empty days", () => {
    expect(shiftNflGameDate("2026-12-20", dates, -1)).toBe("2026-12-19");
    expect(shiftNflGameDate("2026-12-21", dates, 1)).toBe("2026-12-24");
  });
});

describe("formatNflMatchupNavLabel", () => {
  it("says Today on the current slate date", () => {
    expect(formatNflMatchupNavLabel("2026-12-20", "2026-12-20")).toBe("Today");
  });

  it("shows weekday and date otherwise", () => {
    expect(formatNflMatchupNavLabel("2026-12-24", "2026-12-22")).toBe(
      "Thu, Dec 24",
    );
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- src/shared/lib/nflGameDates.test.ts`

Expected: FAIL with cannot find module `./nflGameDates`.

- [ ] **Step 3: Implement the helpers**

Create `frontend/src/shared/lib/nflGameDates.ts`:

```ts
const ET = "America/New_York";

export function defaultNflGameDate(today: string, dates: string[]): string {
  if (dates.length === 0) return today;
  if (dates.includes(today)) return today;
  const next = dates.find((date) => date > today);
  return next ?? dates[dates.length - 1]!;
}

export function resolveNflGameDate(
  requested: string | null,
  today: string,
  dates: string[],
): string {
  if (requested && dates.includes(requested)) return requested;
  return defaultNflGameDate(today, dates);
}

export function shiftNflGameDate(
  selected: string,
  dates: string[],
  delta: -1 | 1,
): string {
  const index = dates.indexOf(selected);
  if (index === -1) return selected;
  return dates[index + delta] ?? selected;
}

export function formatNflMatchupNavLabel(dateIso: string, today: string): string {
  if (dateIso === today) return "Today";
  const date = new Date(`${dateIso}T12:00:00-04:00`);
  return new Intl.DateTimeFormat("en-US", {
    timeZone: ET,
    weekday: "short",
    month: "short",
    day: "numeric",
  }).format(date);
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- src/shared/lib/nflGameDates.test.ts`

Expected: PASS

---

### Task 6: NFL scoreboard hooks

**Files:**
- Create: `frontend/src/features/nfl/hooks/useNflScoreboard.ts`
- Create: `frontend/src/features/nfl/hooks/useNflGameDates.ts`
- Create: `frontend/src/features/nfl/hooks/useNflScoreboard.test.tsx`

**Interfaces:**
- Consumes: `fetchNflScoreboard`, `fetchNflScoreboardByDate`, `fetchNflScoreboardDates`
- Produces: `useNflScoreboard(dateEt?: string)` with `{ games, isLoading, hasNeverLoaded }`; `useNflGameDates()` with `{ dates, isLoading, hasNeverLoaded }`

- [ ] **Step 1: Write the failing hook test**

Create `frontend/src/features/nfl/hooks/useNflScoreboard.test.tsx`:

```tsx
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useNflScoreboard } from "./useNflScoreboard";

vi.mock("@/shared/lib/matchupSlateDate", async (importOriginal) => {
  const actual =
    await importOriginal<typeof import("@/shared/lib/matchupSlateDate")>();
  return { ...actual, slateEtDate: () => "2026-12-20" };
});

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

describe("useNflScoreboard", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          date: "2026-12-20",
          fetched_at: "",
          games: [{ id: "espn-1", league: "nfl" }],
        }),
      }),
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it("loads today's NFL scoreboard", async () => {
    const { result } = renderHook(() => useNflScoreboard("2026-12-20"), {
      wrapper,
    });
    await waitFor(() => expect(result.current.games).toHaveLength(1));
    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/nfl/scoreboard/today"),
      expect.any(Object),
    );
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- src/features/nfl/hooks/useNflScoreboard.test.tsx`

Expected: FAIL with cannot find module `./useNflScoreboard`.

- [ ] **Step 3: Implement the hooks**

Create `frontend/src/features/nfl/hooks/useNflScoreboard.ts`:

```ts
import { useQuery } from "@tanstack/react-query";
import { slateEtDate } from "@/shared/lib/matchupSlateDate";
import {
  fetchNflScoreboard,
  fetchNflScoreboardByDate,
} from "@/shared/lib/api";
import { shouldPollScoreboard } from "@/shared/lib/mapScoreboard";

const REFETCH_MS = 18_000;

export function useNflScoreboard(dateEt?: string) {
  const today = slateEtDate();
  const selected = dateEt ?? today;
  const isToday = selected === today;

  const query = useQuery({
    queryKey: isToday
      ? ["nfl", "scoreboard", "today"]
      : ["nfl", "scoreboard", selected],
    queryFn: () =>
      isToday ? fetchNflScoreboard() : fetchNflScoreboardByDate(selected),
    refetchInterval: (q) =>
      isToday && shouldPollScoreboard(q.state.data?.games)
        ? REFETCH_MS
        : false,
  });

  const games = query.data?.games ?? [];
  return {
    ...query,
    games,
    shouldPoll: isToday && shouldPollScoreboard(query.data?.games),
    hasNeverLoaded: query.isError && query.data === undefined,
  };
}
```

Create `frontend/src/features/nfl/hooks/useNflGameDates.ts`:

```ts
import { useQuery } from "@tanstack/react-query";
import { fetchNflScoreboardDates } from "@/shared/lib/api";

export function useNflGameDates() {
  const query = useQuery({
    queryKey: ["nfl", "scoreboard", "dates"],
    queryFn: fetchNflScoreboardDates,
  });
  return {
    ...query,
    dates: query.data?.dates ?? [],
    hasNeverLoaded: query.isError && query.data === undefined,
  };
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- src/features/nfl/hooks/useNflScoreboard.test.tsx`

Expected: PASS

---

### Task 7: Add NFL to Games navigation

**Files:**
- Modify: `frontend/src/features/home/lib/appNav.ts`
- Modify: `frontend/src/features/home/lib/appNav.test.ts`
- Modify: `frontend/src/features/basketball/league/MatchupsHeader.test.tsx`

**Interfaces:**
- Consumes: `LeagueSlug` now includes `"nfl"`
- Produces: `sectionHref("nfl", "Games") === "/nfl/matchups"`; `homeMatchupsHref("/nfl/prop_picks") === "/nfl/matchups"`; Games pills include NFL after NBA

- [ ] **Step 1: Write the failing nav tests**

Update `frontend/src/features/home/lib/appNav.test.ts`:

```ts
  it("lists MLB, WNBA, NBA, then NFL", () => {
    expect(orderedNavLeagues().map((l) => l.id)).toEqual([
      "mlb",
      "wnba",
      "nba",
      "nfl",
    ]);
  });
```

Replace `"lists MLB, WNBA, then NBA"`.

```ts
  it("lists NBA, WNBA, MLB, NFL with matchups hrefs", () => {
    expect(NAV_LEAGUES.map((l) => l.id)).toEqual(["nba", "wnba", "mlb", "nfl"]);
    expect(NAV_LEAGUES[3]?.href).toBe("/nfl/matchups");
  });
```

Replace the current `NAV_LEAGUES` test.

```ts
  it("returns NFL Props and Games", () => {
    expect(sectionHref("nfl", "Props")).toBe("/nfl/prop_picks");
    expect(sectionHref("nfl", "Games")).toBe("/nfl/matchups");
  });
```

```ts
    expect(homeMatchupsHref("/nfl/prop_picks")).toBe("/nfl/matchups");
```

Keep tennis Games null and tennis matchups fallback to MLB.

In `MatchupsHeader.test.tsx`, expect an NFL pill linking to `/nfl/matchups`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- src/features/home/lib/appNav.test.ts src/features/basketball/league/MatchupsHeader.test.tsx`

Expected: FAIL because NFL is missing from Games nav.

- [ ] **Step 3: Update nav helpers**

In `frontend/src/features/home/lib/appNav.ts`:

- Change the comment to `NFL has props and a matchups slate. Tennis has props and no matchups slate.`
- `PropsLeagueSlug` stays `LeagueSlug | "tennis"` once `LeagueSlug` includes `nfl`. If `LeagueSlug` includes `nfl`, use `export type PropsLeagueSlug = LeagueSlug | "tennis";`
- Add `{ id: "nfl", label: "NFL", icon: NFL_LOGO, href: "/nfl/matchups" }` to `NAV_LEAGUES`
- `LEAGUE_PILL_ORDER`: `["mlb", "wnba", "nba", "nfl"]`
- `orderedPropsLeagues`: matchup leagues already include NFL, then append tennis only
- `sectionHref`: only tennis returns null for Games; NFL uses `/${league}/matchups`
- `homeMatchupsHref`: only tennis falls back to MLB

Keep `NFL_PROPS_LEAGUE` only if Props pills still need a separate object. After NFL is in `NAV_LEAGUES`, `orderedPropsLeagues` should be `[...orderedNavLeagues(), TENNIS_PROPS_LEAGUE]`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- src/features/home/lib/appNav.test.ts src/features/basketball/league/MatchupsHeader.test.tsx`

Expected: PASS

---

### Task 8: Render `/nfl/matchups`

**Files:**
- Modify: `frontend/src/features/basketball/league/MatchupsPanel.tsx`
- Modify: `frontend/src/pages/LeagueMatchupsPage.tsx`
- Modify: `frontend/src/pages/LeagueMatchupsPage.test.tsx`
- Modify: `frontend/src/app/AppRouter.tsx`
- Modify: `frontend/src/app/AppRouter.test.tsx`

**Interfaces:**
- Consumes: `useNflGameDates`, `useNflScoreboard`, `resolveNflGameDate`, `shiftNflGameDate`, `formatNflMatchupNavLabel`
- Produces: `/nfl/matchups` page with Live now / Rest of the slate and NFL date arrows

- [ ] **Step 1: Write the failing page tests**

In `LeagueMatchupsPage.test.tsx`, mock the NFL hooks:

```ts
vi.mock("@/features/nfl/hooks/useNflScoreboard", () => ({
  useNflScoreboard: (dateEt?: string) => ({
    games: [
      {
        id: "espn-live",
        espn_event_id: "1",
        league: "nfl",
        status: "live",
        status_label: "Q2 8:21",
        away: {
          abbrev: "CHI",
          name: "Chicago Bears",
          score: 14,
          logo_url: null,
        },
        home: {
          abbrev: "BUF",
          name: "Buffalo Bills",
          score: 17,
          logo_url: null,
        },
      },
      {
        id: "espn-final",
        espn_event_id: "2",
        league: "nfl",
        status: "final",
        status_label: "Final",
        away: {
          abbrev: "SEA",
          name: "Seattle Seahawks",
          score: 20,
          logo_url: null,
        },
        home: {
          abbrev: "PHI",
          name: "Philadelphia Eagles",
          score: 23,
          logo_url: null,
        },
      },
    ],
    isLoading: false,
    hasNeverLoaded: false,
    data: { date: dateEt ?? "2026-08-01", games: [], fetched_at: "" },
  }),
}));

vi.mock("@/features/nfl/hooks/useNflGameDates", () => ({
  useNflGameDates: () => ({
    dates: ["2026-07-30", "2026-08-01", "2026-08-02"],
    isLoading: false,
    hasNeverLoaded: false,
  }),
}));
```

Keep `slateEtDate` mocked to `"2026-08-01"` for these tests. Add route `/nfl/matchups` to `renderAt`.

```ts
  it("renders NFL live now and rest of the slate", () => {
    renderAt("/nfl/matchups");
    expect(screen.getByRole("heading", { name: "Live now" })).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Rest of the slate" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Chicago Bears")).toBeInTheDocument();
    expect(screen.queryByTestId("matchup-card-chevron")).not.toBeInTheDocument();
  });

  it("moves NFL date nav across game dates only", async () => {
    const user = userEvent.setup();
    renderAt("/nfl/matchups");
    await user.click(screen.getByRole("button", { name: /previous day/i }));
    expect(screen.getByRole("button", { name: "Thu, Jul 30" })).toBeInTheDocument();
  });
```

Add `AppRouter.test.tsx`:

```ts
  it("renders NFL matchups slate at /nfl/matchups", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/api/nfl/scoreboard/dates")) {
        return {
          ok: true,
          json: async () => ({
            dates: ["2026-12-20"],
            fetched_at: "",
          }),
        };
      }
      if (String(url).includes("/api/nfl/scoreboard")) {
        return {
          ok: true,
          json: async () => ({ date: "2026-12-20", fetched_at: "", games: [] }),
        };
      }
      return {
        ok: true,
        json: async () => ({ date: "2026-07-29", fetched_at: "", games: [] }),
      };
    });
    renderWithProviders(["/nfl/matchups"]);
    expect(
      await screen.findByRole("heading", { name: "Games" }),
    ).toBeInTheDocument();
    expect(
      within(screen.getByTestId("matchups-header")).getByRole("link", {
        name: "NFL",
      }),
    ).toHaveAttribute("href", "/nfl/matchups");
  });
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- src/pages/LeagueMatchupsPage.test.tsx src/app/AppRouter.test.tsx`

Expected: FAIL because `/nfl/matchups` is not routed.

- [ ] **Step 3: Implement the page, date label, and route**

In `MatchupsPanel.tsx`, add optional props to `MatchupsDateNav`:

```ts
  formatLabel?: (selectedDate: string, todayDate: string) => string;
```

Default to `formatMatchupNavLabel`. NFL passes `formatNflMatchupNavLabel`.

In `LeagueMatchupsPage.tsx`, import the NFL hooks and date helpers, add `if (league === "nfl") return <NflMatchupsPage />;`, and add:

```tsx
function NflMatchupsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const today = slateEtDate();
  const raw = searchParams.get("date");
  const { dates, isLoading: datesLoading, hasNeverLoaded: datesFailed } =
    useNflGameDates();
  const selectedDate = datesFailed
    ? today
    : resolveNflGameDate(isValidEtDate(raw) ? raw : null, today, dates);

  useEffect(() => {
    if (datesLoading || datesFailed) return;
    if (raw !== null && !dates.includes(raw)) {
      if (selectedDate === today) setSearchParams({}, { replace: true });
      else setSearchParams({ date: selectedDate }, { replace: true });
    }
  }, [raw, dates, datesLoading, datesFailed, selectedDate, today, setSearchParams]);

  const { games, isLoading, hasNeverLoaded } = useNflScoreboard(selectedDate);
  const matchupGames = mapToMatchupGames(games);

  const setDate = (next: string) => {
    if (next === today) setSearchParams({});
    else setSearchParams({ date: next });
  };

  return (
    <MatchupsShell
      dateNav={
        <MatchupsDateNav
          selectedDate={selectedDate}
          todayDate={today}
          formatLabel={formatNflMatchupNavLabel}
          onPrevDay={() => setDate(shiftNflGameDate(selectedDate, dates, -1))}
          onNextDay={() => setDate(shiftNflGameDate(selectedDate, dates, 1))}
          onGoToday={() => setDate(defaultNflGameDate(today, dates))}
        />
      }
    >
      <MatchupsPanel
        games={matchupGames}
        isLoading={isLoading || datesLoading}
        isError={hasNeverLoaded || datesFailed}
      />
    </MatchupsShell>
  );
}
```

`onGoToday` uses `defaultNflGameDate` so the Today button on a Tuesday still lands on Thursday or Sunday. When the selected date is not the calendar today, the center label shows the weekday date, and clicking it still jumps to the default NFL date.

In `AppRouter.tsx`:

```tsx
        <Route
          path="/nfl/matchups"
          element={<LeagueMatchupsPage league="nfl" />}
        />
```

Place it next to the other NFL routes.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- src/pages/LeagueMatchupsPage.test.tsx src/app/AppRouter.test.tsx src/features/home/lib/appNav.test.ts`

Expected: PASS

- [ ] **Step 5: Run the full unit suites**

Run:

```bash
PYTHONPATH=backend python -m pytest backend/tests/ -m "not integration" -q
cd frontend && npm test
```

Expected: PASS

- [ ] **Step 6: Verify in the browser**

Start backend and frontend if they are not already running. Open `http://localhost:5173/nfl/matchups`.

Check:

- Games pills include NFL
- Live now / Rest of the slate render for the selected date
- Date label is Today or a weekday date
- Previous/next skip empty days
- Cards do not navigate to `/games/:id`
- From `/nfl/prop_picks`, sidebar Games opens `/nfl/matchups`

If the local servers are not running, report that browser verification did not run.

---

## Spec coverage

- `/nfl/matchups`, Games pills, sidebar Games link: Tasks 7–8
- Date list from ESPN, skip empty days, Tuesday → Thursday or Sunday: Tasks 2, 5, 8
- Scoreboard today/date, 3 AM rollover, overnight carryover: Tasks 1, 3
- Status labels, hidden scheduled scores: Task 1
- Cards not links, no odds, no game detail: Tasks 4, 8
- 502 / unable to load: Tasks 3, 8
- Tests listed in the spec: Tasks 1–8
