"""Compare the engine data date with the last completed NBA game."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
_LAST_COMPLETED: tuple[float, str | None] | None = None


def is_data_stale(data_date: str | None, last_completed: str | None, *, days: int = 3) -> bool:
    if not data_date or not last_completed:
        return False
    lag = date.fromisoformat(last_completed) - date.fromisoformat(data_date)
    return lag.days > days


async def last_completed_nba_date() -> str | None:
    """Most recent ET date with a finished NBA game, looking back up to 10 days."""
    global _LAST_COMPLETED
    now = datetime.now(ET).timestamp()
    if _LAST_COMPLETED is not None and now - _LAST_COMPLETED[0] < 15 * 60:
        return _LAST_COMPLETED[1]
    from app.domains.nba.scoreboard import get_scoreboard_for_date

    today = datetime.now(ET).date()
    found = None
    for delta in range(0, 10):
        day = (today - timedelta(days=delta)).isoformat()
        try:
            board = await get_scoreboard_for_date(day)
        except Exception:
            continue
        if any(game.status == "final" for game in board.games):
            found = day
            break
    _LAST_COMPLETED = (now, found)
    return found


async def apply_data_freshness(info: dict) -> dict:
    packed = dict(info)
    last = await last_completed_nba_date()
    packed["data_stale"] = is_data_stale(packed.get("data_date"), last)
    return packed
