"""Decide whether a scraped game is already live or finished.

Odds scrapers drop those games so boards stay on the upcoming slate.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

# Status text that means the game is no longer pregame, regardless of clock.
_STARTED_STATUSES = frozenset(
    {
        "live",
        "inprogress",
        "started",
        "ongoing",
        "scoring",
        "inplay",
        "halftime",
        "closed",
        "final",
        "finished",
        "complete",
        "completed",
        "settled",
        "resulted",
        "ended",
    }
)


def _status_token(status: Any) -> str:
    return re.sub(r"[^a-z]", "", str(status or "").lower())


def _parse_start(start: Any) -> datetime | None:
    if isinstance(start, datetime):
        parsed = start
    elif isinstance(start, str):
        text = start.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def game_has_started(
    start: Any,
    status: Any = None,
    now: datetime | None = None,
) -> bool:
    """True when a game is live, finished, or already past its start time."""
    if _status_token(status) in _STARTED_STATUSES:
        return True
    kickoff = _parse_start(start)
    if kickoff is None:
        return False
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    else:
        current = current.astimezone(timezone.utc)
    return kickoff <= current
