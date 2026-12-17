"""Skip Pinnacle when a league has no posted slate.

Windows cover the regular season and playoffs in America/Los_Angeles.
They are inclusive and a little wide so opening week and the last
playoff series are still scraped. A span that starts after it ends
wraps across New Year (NBA and NFL).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

_PACIFIC = ZoneInfo("America/Los_Angeles")

# (start month, start day), (end month, end day).
_SEASONS: dict[str, tuple[tuple[int, int], tuple[int, int]]] = {
    "nba": ((10, 1), (6, 30)),
    "nfl": ((8, 1), (2, 15)),
    "mlb": ((3, 15), (11, 10)),
    "wnba": ((5, 1), (10, 25)),
}


def _pacific_date(now: datetime | date | None) -> date:
    if now is None:
        return datetime.now(_PACIFIC).date()
    if isinstance(now, datetime):
        if now.tzinfo is None:
            return now.date()
        return now.astimezone(_PACIFIC).date()
    return now


def _in_window(
    month_day: tuple[int, int],
    start: tuple[int, int],
    end: tuple[int, int],
) -> bool:
    if start <= end:
        return start <= month_day <= end
    return month_day >= start or month_day <= end


def league_in_season(league: str, now: datetime | date | None = None) -> bool:
    """True when *league* should have Pinnacle odds on *now* (default: today)."""
    window = _SEASONS.get(league.strip().lower())
    if window is None:
        return True
    today = _pacific_date(now)
    return _in_window((today.month, today.day), window[0], window[1])


def off_season_skip(
    league: str,
    now: datetime | date | None = None,
) -> tuple[dict[str, Any], bool] | None:
    """Success payload when *league* is off, otherwise None so the scrape proceeds."""
    key = league.strip().lower()
    if league_in_season(key, now):
        return None
    print(f"[{key}] Off season; skipping Pinnacle odds.", flush=True)
    return {"league": key, "skipped": "off_season", "games": []}, True
