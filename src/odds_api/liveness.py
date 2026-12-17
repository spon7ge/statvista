"""Which boards and quotes a read is allowed to return.

The slate rolls at 06:00 America/New_York. A board from the previous slate
is not served, even if Redis still holds it. A quote whose game has started
is dropped. A board older than ODDS_STALE_AFTER_SECONDS is still listed and
marked stale. include_stale=false drops its quotes and leaves the board row.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

_NEW_YORK = ZoneInfo("America/New_York")


def slate_start(now: datetime) -> datetime:
    """Most recent 06:00 America/New_York at or before ``now``."""
    local = now.astimezone(_NEW_YORK)
    start = local.replace(hour=6, minute=0, second=0, microsecond=0)
    if local < start:
        start -= timedelta(days=1)
    return start


def board_in_slate(scraped_at: datetime, now: datetime) -> bool:
    return scraped_at >= slate_start(now)


def age_seconds(scraped_at: datetime, now: datetime) -> int:
    return max(0, int((now - scraped_at).total_seconds()))


def is_stale(scraped_at: datetime, now: datetime, stale_after_seconds: int) -> bool:
    # Same truncation as age_s, so a board cannot be stale at age_s 900.
    return age_seconds(scraped_at, now) > stale_after_seconds


def quote_still_pending(start_time: datetime | None, now: datetime) -> bool:
    """Started games leave the board. A missing start stays."""
    if start_time is None:
        return True
    return start_time > now
