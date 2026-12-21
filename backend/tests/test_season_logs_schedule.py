"""Next-run clock for the stats container, including DST gaps and folds."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.jobs import season_logs_schedule as schedule

ROOT = Path(__file__).resolve().parents[2]

LA = "America/Los_Angeles"


def _la(year: int, month: int, day: int, hour: int, minute: int, second: int = 0, fold: int = 0):
    return datetime(year, month, day, hour, minute, second, tzinfo=ZoneInfo(LA), fold=fold)


def test_next_run_is_later_the_same_day():
    nxt = schedule.next_run_at(_la(2026, 6, 15, 1, 0), "03:00", LA)
    assert nxt.astimezone(timezone.utc) == datetime(2026, 6, 15, 10, 0, tzinfo=timezone.utc)


def test_next_run_is_tomorrow_after_the_clock_has_passed():
    nxt = schedule.next_run_at(_la(2026, 6, 15, 4, 0), "03:00", LA)
    assert nxt.astimezone(timezone.utc) == datetime(2026, 6, 16, 10, 0, tzinfo=timezone.utc)


def test_exact_run_time_waits_until_tomorrow():
    now = _la(2026, 6, 15, 3, 0)
    assert schedule.seconds_until_next("03:00", LA, now=now) == 24 * 60 * 60


def test_seconds_until_next_rounds_up_so_the_loop_does_not_spin():
    now = _la(2026, 6, 15, 2, 59, 59)
    now = now.replace(microsecond=100_000)
    assert schedule.seconds_until_next("03:00", LA, now=now) == 1


def test_spring_forward_0300_is_half_an_hour_after_0130():
    # 2026-03-08: 02:00 PST jumps to 03:00 PDT. 01:30 PST is 09:30 UTC
    # and 03:00 PDT is 10:00 UTC.
    now = _la(2026, 3, 8, 1, 30)
    nxt = schedule.next_run_at(now, "03:00", LA)
    assert nxt.astimezone(timezone.utc) == datetime(2026, 3, 8, 10, 0, tzinfo=timezone.utc)
    assert schedule.seconds_until_next("03:00", LA, now=now) == 30 * 60


def test_a_run_time_inside_the_spring_forward_gap_is_skipped():
    # 02:30 does not exist on 2026-03-08. The next real 02:30 is the next day.
    now = _la(2026, 3, 8, 1, 0)
    nxt = schedule.next_run_at(now, "02:30", LA)
    assert nxt.astimezone(timezone.utc) == datetime(2026, 3, 9, 9, 30, tzinfo=timezone.utc)


def test_fall_back_0300_includes_the_repeated_hour():
    # 2026-11-01: 02:00 PDT falls back to 01:00 PST. 01:00 PDT is 08:00 UTC
    # and 03:00 PST is 11:00 UTC, three hours later.
    now = _la(2026, 11, 1, 1, 0)
    nxt = schedule.next_run_at(now, "03:00", LA)
    assert nxt.astimezone(timezone.utc) == datetime(2026, 11, 1, 11, 0, tzinfo=timezone.utc)
    assert schedule.seconds_until_next("03:00", LA, now=now) == 3 * 60 * 60


def test_fall_back_picks_the_first_future_ambiguous_clock():
    now = _la(2026, 11, 1, 1, 0, fold=0)
    nxt = schedule.next_run_at(now, "01:30", LA)
    assert nxt.astimezone(timezone.utc) == datetime(2026, 11, 1, 8, 30, tzinfo=timezone.utc)


def test_fall_back_uses_the_second_occurrence_after_the_first_has_passed():
    now = _la(2026, 11, 1, 1, 45, fold=0)
    nxt = schedule.next_run_at(now, "01:30", LA)
    assert nxt.astimezone(timezone.utc) == datetime(2026, 11, 1, 9, 30, tzinfo=timezone.utc)


def test_rejects_a_bad_run_at():
    with pytest.raises(ValueError):
        schedule.next_run_at(_la(2026, 6, 15, 1, 0), "25:00", LA)


def test_rejects_an_unknown_timezone():
    with pytest.raises(ValueError):
        schedule.next_run_at(_la(2026, 6, 15, 1, 0), "03:00", "Not/AZone")


def test_cli_prints_seconds(monkeypatch, capsys):
    monkeypatch.setattr(schedule, "seconds_until_next", lambda run_at, tz_name, now=None: 90)
    assert schedule.main(["--seconds", "03:00", LA]) == 0
    assert capsys.readouterr().out.strip() == "90"


def test_cli_rejects_an_unknown_timezone(capsys):
    assert schedule.main(["--check-tz", "Not/AZone"]) == 2
    assert "Not/AZone" in capsys.readouterr().err


def test_entrypoint_delegates_the_next_run_to_the_helper():
    script = (ROOT / "docker" / "stats-entrypoint.sh").read_text()
    assert "python -m app.jobs.season_logs_schedule --seconds" in script
    assert "SEASON_LOGS_RUN_AT" in script
    assert "SEASON_LOGS_TZ" in script
    assert "SEASON_LOGS_LEAGUES" in script
    assert "set +e" in script
    assert "SEASON_LOGS_NFL_WEEKDAY" in script
    assert "python -m app.jobs.refresh_nfl_logs" in script
    assert "python -m app.jobs.season_logs_schedule --is-weekday" in script
    assert ".stats-alive" in script


def test_next_weekly_run_waits_until_the_same_clock_next_week():
    now = _la(2026, 6, 16, 3, 0)
    assert now.weekday() == 1
    nxt = schedule.next_weekly_run(now, "tue", "03:00", LA)
    assert nxt.astimezone(timezone.utc) == datetime(2026, 6, 23, 10, 0, tzinfo=timezone.utc)


def test_is_weekday_uses_the_schedule_timezone():
    now = _la(2026, 6, 16, 3, 0)
    assert schedule.is_weekday("tue", LA, now=now)
    assert not schedule.is_weekday("wed", LA, now=now)
