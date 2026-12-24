"""NFL passer rating as a number.

Team preview formats this value for display. Player stat lines keep the
one-decimal number. The formula lives here so both callers share it.
"""

from __future__ import annotations

from typing import Any


def passer_rating(
    completions: Any,
    attempts: Any,
    yards: Any,
    touchdowns: Any,
    interceptions: Any,
) -> float | None:
    att = _as_float(attempts)
    if att is None or att <= 0:
        return None
    cmp_ = _as_float(completions) or 0.0
    yds = _as_float(yards) or 0.0
    tds = _as_float(touchdowns) or 0.0
    ints = _as_float(interceptions) or 0.0
    a = max(0.0, min(2.375, ((cmp_ / att) - 0.3) * 5))
    b = max(0.0, min(2.375, ((yds / att) - 3) * 0.25))
    c = max(0.0, min(2.375, (tds / att) * 20))
    d = max(0.0, min(2.375, 2.375 - ((ints / att) * 25)))
    return ((a + b + c + d) / 6) * 100


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number
