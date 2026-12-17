"""Pregame clock used by the odds scrapers."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.scrapers.game_clock import game_has_started


NOW = datetime(2026, 12, 16, 20, 0, tzinfo=timezone.utc)


def test_missing_start_without_live_status_is_not_started() -> None:
    assert game_has_started(None, now=NOW) is False
    assert game_has_started("", status="scheduled", now=NOW) is False


def test_future_start_is_not_started() -> None:
    start = (NOW + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert game_has_started(start, status="scheduled", now=NOW) is False


def test_past_start_has_started() -> None:
    start = (NOW - timedelta(minutes=1)).isoformat()
    assert game_has_started(start, now=NOW) is True


@pytest.mark.parametrize(
    "status",
    ["live", "in_progress", "STARTED", "final", "closed", "completed"],
)
def test_live_or_final_status_has_started_even_if_start_is_future(status: str) -> None:
    start = (NOW + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert game_has_started(start, status=status, now=NOW) is True
