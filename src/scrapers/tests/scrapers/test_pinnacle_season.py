"""Pinnacle skips leagues that are outside their odds season."""

from __future__ import annotations

import importlib.util
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from src.scrapers.pinnacle_season import league_in_season, off_season_skip

_LA = ZoneInfo("America/Los_Angeles")
_SCRAPERS = Path(__file__).resolve().parents[2]


def test_december_slate_is_nba_and_nfl_only() -> None:
    """2026-12-17: NBA and NFL are posted; MLB and WNBA are off."""
    today = date(2026, 12, 17)
    assert league_in_season("nba", today) is True
    assert league_in_season("nfl", today) is True
    assert league_in_season("mlb", today) is False
    assert league_in_season("wnba", today) is False


@pytest.mark.parametrize(
    ("league", "inside", "outside"),
    [
        ("nba", date(2026, 10, 1), date(2026, 9, 30)),
        ("nba", date(2026, 6, 30), date(2026, 7, 1)),
        ("nfl", date(2026, 8, 1), date(2026, 7, 31)),
        ("nfl", date(2027, 2, 15), date(2027, 2, 16)),
        ("mlb", date(2026, 3, 15), date(2026, 3, 14)),
        ("mlb", date(2026, 11, 10), date(2026, 11, 11)),
        ("wnba", date(2026, 5, 1), date(2026, 4, 30)),
        ("wnba", date(2026, 10, 25), date(2026, 10, 26)),
    ],
)
def test_season_windows_are_inclusive(
    league: str, inside: date, outside: date
) -> None:
    assert league_in_season(league, inside) is True
    assert league_in_season(league, outside) is False


def test_season_uses_pacific_date() -> None:
    # 2026-10-01 06:30 UTC is still 2026-09-30 in Los Angeles.
    before_open = datetime(2026, 10, 1, 6, 30, tzinfo=timezone.utc)
    after_open = datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc)
    assert league_in_season("nba", before_open) is False
    assert league_in_season("nba", after_open) is True


def test_league_name_is_case_insensitive() -> None:
    assert league_in_season("MLB", date(2026, 12, 17)) is False
    assert league_in_season(" Wnba ", date(2026, 6, 1)) is True


def test_unknown_league_is_not_skipped() -> None:
    assert league_in_season("nhl", date(2026, 12, 17)) is True


def test_off_season_skip_returns_success_payload() -> None:
    skipped = off_season_skip("mlb", now=date(2026, 12, 17))
    assert skipped == (
        {"league": "mlb", "skipped": "off_season", "games": []},
        True,
    )
    assert off_season_skip("nba", now=date(2026, 12, 17)) is None


def _load(module_name: str, relative: str):
    path = _SCRAPERS / relative
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


class _DriverUsed(Exception):
    pass


@pytest.mark.parametrize(
    ("module_name", "relative", "league", "off_day"),
    [
        ("mlb_pinnacle_off_season", "mlb/mlb_pinnacle.py", "mlb", date(2026, 12, 17)),
        ("wnba_pinnacle_off_season", "wnba/wnba_pinnacle.py", "wnba", date(2026, 12, 17)),
        ("nba_pinnacle_off_season", "nba/nba_pinnacle.py", "nba", date(2026, 7, 15)),
        ("nfl_pinnacle_off_season", "nfl/nfl_pinnacle.py", "nfl", date(2026, 7, 15)),
    ],
)
def test_run_skips_off_season_without_opening_chrome(
    module_name: str,
    relative: str,
    league: str,
    off_day: date,
    tmp_path: Path,
) -> None:
    mod = _load(module_name, relative)
    scraper = mod.PinnacleScraper() if league == "nfl" else mod.PinnacleScraper(league)
    scraper.output_path = str(tmp_path / f"pinnacle_{league}_props.parquet")

    def _no_browser(*_args, **_kwargs):
        raise _DriverUsed(league)

    scraper._build_driver = _no_browser
    if hasattr(scraper, "build_driver"):
        scraper.build_driver = _no_browser

    when = datetime(off_day.year, off_day.month, off_day.day, 12, tzinfo=_LA)
    payload, db_ok = scraper.run(now=when)

    assert db_ok is True
    assert payload["league"] == league
    assert payload["skipped"] == "off_season"
    assert payload["games"] == []
    assert list(tmp_path.iterdir()) == []
