"""Data is stale when it lags the last completed NBA game by more than 3 days."""

from app.domains.nba.simulation.freshness import is_data_stale


def test_data_is_fresh_within_three_days_of_the_last_game() -> None:
    assert is_data_stale("2026-12-22", "2026-12-25") is False
    assert is_data_stale("2026-12-25", "2026-12-25") is False


def test_data_is_stale_when_more_than_three_days_behind() -> None:
    assert is_data_stale("2026-12-21", "2026-12-25") is True
    assert is_data_stale("2026-12-13", "2026-12-25") is True


def test_missing_dates_are_not_marked_stale() -> None:
    assert is_data_stale(None, "2026-12-25") is False
    assert is_data_stale("2026-12-13", None) is False
