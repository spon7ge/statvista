"""Next wall-clock run for the season-log container.

A DST spring-forward gap is not a real local time, so that clock is skipped.
A fall-back fold happens twice; the soonest future instant is the one we wait for.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_RUN_AT = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_WEEKDAYS = {
    "mon": 0,
    "tue": 1,
    "wed": 2,
    "thu": 3,
    "fri": 4,
    "sat": 5,
    "sun": 6,
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}


def parse_run_at(value: str) -> tuple[int, int]:
    match = _RUN_AT.fullmatch(value)
    if match is None:
        raise ValueError(f"SEASON_LOGS_RUN_AT must be HH:MM, got: {value}")
    return int(match.group(1)), int(match.group(2))


def parse_weekday(value: str) -> int:
    key = value.strip().lower()
    if key not in _WEEKDAYS:
        raise ValueError(
            "SEASON_LOGS_NFL_WEEKDAY must be mon, tue, wed, thu, fri, sat, or sun, "
            f"got: {value}"
        )
    return _WEEKDAYS[key]


def is_weekday(weekday: str, tz_name: str, now: datetime | None = None) -> bool:
    """True when ``now`` falls on ``weekday`` in ``tz_name``."""
    tz = parse_tz(tz_name)
    moment = now if now is not None else datetime.now(tz)
    if moment.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return moment.astimezone(tz).weekday() == parse_weekday(weekday)


def next_weekly_run(now: datetime, weekday: str, run_at: str, tz_name: str) -> datetime:
    """The next ``weekday`` at HH:MM in ``tz_name`` strictly after ``now``."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    wanted = parse_weekday(weekday)
    hour, minute = parse_run_at(run_at)
    tz = parse_tz(tz_name)
    local_now = now.astimezone(tz)
    candidates: list[datetime] = []
    for offset in range(21):
        day = local_now.date() + timedelta(days=offset)
        if day.weekday() != wanted:
            continue
        for fold in (0, 1):
            candidate = datetime(
                day.year,
                day.month,
                day.day,
                hour,
                minute,
                tzinfo=tz,
                fold=fold,
            )
            if not _wall_time_exists(candidate):
                continue
            if _instant(candidate) <= _instant(now):
                continue
            candidates.append(candidate)
    if not candidates:
        raise RuntimeError(
            f"no {weekday} {run_at} run after {now.isoformat()} in {tz_name}"
        )
    return min(candidates, key=lambda item: item.astimezone(timezone.utc))


def parse_tz(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"SEASON_LOGS_TZ is not a known timezone, got: {name}") from exc


def next_run_at(now: datetime, run_at: str, tz_name: str) -> datetime:
    """The next HH:MM in ``tz_name`` strictly after ``now``."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    hour, minute = parse_run_at(run_at)
    tz = parse_tz(tz_name)
    local_now = now.astimezone(tz)
    candidates: list[datetime] = []
    for offset in range(3):
        day = local_now.date() + timedelta(days=offset)
        for fold in (0, 1):
            candidate = datetime(
                day.year,
                day.month,
                day.day,
                hour,
                minute,
                tzinfo=tz,
                fold=fold,
            )
            if not _wall_time_exists(candidate):
                continue
            # Same tzinfo subtracts the wall clock and ignores a DST offset
            # change. Compare instants so the repeated fall-back hour counts.
            if _instant(candidate) <= _instant(now):
                continue
            candidates.append(candidate)
    if not candidates:
        raise RuntimeError(f"no {run_at} run after {now.isoformat()} in {tz_name}")
    return min(candidates, key=lambda item: item.astimezone(timezone.utc))


def seconds_until_next(
    run_at: str, tz_name: str, now: datetime | None = None
) -> int:
    """Whole seconds to sleep. Rounded up so the loop cannot wake early and spin."""
    tz = parse_tz(tz_name)
    moment = now if now is not None else datetime.now(tz)
    target = next_run_at(moment, run_at, tz_name)
    delta = (_instant(target) - _instant(moment)).total_seconds()
    return max(1, math.ceil(delta - 1e-6))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Season-log schedule helper")
    parser.add_argument("--check-tz", metavar="TZ")
    parser.add_argument("--seconds", nargs=2, metavar=("HH:MM", "TZ"))
    parser.add_argument("--is-weekday", nargs=2, metavar=("WEEKDAY", "TZ"))
    args = parser.parse_args(argv)
    try:
        if args.check_tz:
            parse_tz(args.check_tz)
            return 0
        if args.seconds:
            run_at, tz_name = args.seconds
            print(seconds_until_next(run_at, tz_name))
            return 0
        if args.is_weekday:
            weekday, tz_name = args.is_weekday
            return 0 if is_weekday(weekday, tz_name) else 1
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    parser.error("pass --check-tz, --seconds, or --is-weekday")
    return 2


def _instant(value: datetime) -> datetime:
    return value.astimezone(timezone.utc)


def _wall_time_exists(candidate: datetime) -> bool:
    """False for a spring-forward gap. Both fall-back folds round-trip."""
    back = candidate.astimezone(timezone.utc).astimezone(candidate.tzinfo)
    return (
        back.replace(tzinfo=None) == candidate.replace(tzinfo=None)
        and back.fold == candidate.fold
        and back.utcoffset() == candidate.utcoffset()
    )


if __name__ == "__main__":
    raise SystemExit(main())
