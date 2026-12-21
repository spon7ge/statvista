from __future__ import annotations

from unittest.mock import patch

import pytest

from app.domains.nfl import scoreboard as svc
from app.domains.nfl.scoreboard import dates_from_espn_events, get_scoreboard_dates


@pytest.fixture(autouse=True)
def clear_dates_cache():
    svc._dates_cache.clear()
    yield
    svc._dates_cache.clear()


def test_dates_from_espn_events_uses_et_calendar_days_and_skips_empty():
    payload = {
        "events": [
            {"id": "1", "date": "2026-12-19T21:00Z"},  # Saturday 4:00 PM ET
            {"id": "2", "date": "2026-12-20T18:00Z"},  # Sunday 1:00 PM ET
            {"id": "3", "date": "2026-12-25T18:00Z"},  # Friday 1:00 PM ET
            {"id": "4", "date": "2026-11-26T01:20Z"},  # Wednesday 8:20 PM ET on Nov 25
        ]
    }
    assert dates_from_espn_events(payload) == [
        "2026-11-25",
        "2026-12-19",
        "2026-12-20",
        "2026-12-25",
    ]


def test_dates_from_espn_events_skips_missing_and_invalid_dates():
    payload = {
        "events": [
            {"id": "1", "date": "2026-12-20T18:00Z"},
            {"id": "2", "date": ""},
            {"id": "3"},
            {"id": "4", "date": "not-a-date"},
        ]
    }
    assert dates_from_espn_events(payload) == ["2026-12-20"]


@pytest.mark.asyncio
async def test_get_scoreboard_dates_unions_month_payloads():
    season = {
        "leagues": [
            {
                "season": {
                    "startDate": "2026-12-01T07:00Z",
                    "endDate": "2027-01-05T07:59Z",
                }
            }
        ],
        "events": [],
    }
    december = {
        "events": [
            {"id": "1", "date": "2026-12-19T21:00Z"},
            {"id": "2", "date": "2026-12-20T18:00Z"},
        ]
    }
    january = {"events": [{"id": "3", "date": "2027-01-03T18:00Z"}]}

    async def fake_month(year_month: str):
        return {"202612": december, "202701": january}[year_month]

    async def fake_current():
        return season

    with (
        patch.object(svc, "fetch_espn_scoreboard_current", side_effect=fake_current),
        patch.object(svc, "fetch_espn_scoreboard_month", side_effect=fake_month),
    ):
        result = await get_scoreboard_dates()

    assert result.dates == ["2026-12-19", "2026-12-20", "2027-01-03"]


@pytest.mark.asyncio
async def test_get_scoreboard_dates_raises_when_every_month_fails():
    season = {
        "leagues": [
            {
                "season": {
                    "startDate": "2026-12-01T07:00Z",
                    "endDate": "2027-01-05T07:59Z",
                }
            }
        ],
        "events": [],
    }

    async def fake_current():
        return season

    async def fake_month(year_month: str):
        raise RuntimeError(f"month {year_month} unavailable")

    with (
        patch.object(svc, "fetch_espn_scoreboard_current", side_effect=fake_current),
        patch.object(svc, "fetch_espn_scoreboard_month", side_effect=fake_month),
    ):
        with pytest.raises(RuntimeError, match="No usable NFL scoreboard dates source"):
            await get_scoreboard_dates()


@pytest.mark.asyncio
async def test_get_scoreboard_dates_keeps_successful_months_and_logs_warning(caplog):
    season = {
        "leagues": [
            {
                "season": {
                    "startDate": "2026-12-01T07:00Z",
                    "endDate": "2027-01-05T07:59Z",
                }
            }
        ],
        "events": [],
    }
    december = {
        "events": [
            {"id": "1", "date": "2026-12-19T21:00Z"},
            {"id": "2", "date": "2026-12-20T18:00Z"},
        ]
    }

    async def fake_current():
        return season

    async def fake_month(year_month: str):
        if year_month == "202612":
            return december
        raise RuntimeError("january unavailable")

    with (
        patch.object(svc, "fetch_espn_scoreboard_current", side_effect=fake_current),
        patch.object(svc, "fetch_espn_scoreboard_month", side_effect=fake_month),
        caplog.at_level("WARNING"),
    ):
        result = await get_scoreboard_dates()

    assert result.dates == ["2026-12-19", "2026-12-20"]
    assert any("202701" in record.message for record in caplog.records)


@pytest.mark.asyncio
async def test_get_scoreboard_dates_does_not_cache_partial_month_union():
    season = {
        "leagues": [
            {
                "season": {
                    "startDate": "2026-12-01T07:00Z",
                    "endDate": "2027-01-05T07:59Z",
                }
            }
        ],
        "events": [],
    }
    december = {
        "events": [
            {"id": "1", "date": "2026-12-19T21:00Z"},
            {"id": "2", "date": "2026-12-20T18:00Z"},
        ]
    }
    january = {"events": [{"id": "3", "date": "2027-01-03T18:00Z"}]}
    january_fails = True
    month_calls: list[str] = []

    async def fake_current():
        return season

    async def fake_month(year_month: str):
        month_calls.append(year_month)
        if year_month == "202612":
            return december
        if january_fails:
            raise RuntimeError("january unavailable")
        return january

    with (
        patch.object(svc, "fetch_espn_scoreboard_current", side_effect=fake_current),
        patch.object(svc, "fetch_espn_scoreboard_month", side_effect=fake_month),
    ):
        first = await get_scoreboard_dates()
        assert first.dates == ["2026-12-19", "2026-12-20"]
        assert svc._dates_cache.get("response") is None

        january_fails = False
        second = await get_scoreboard_dates()

    assert second.dates == ["2026-12-19", "2026-12-20", "2027-01-03"]
    assert month_calls.count("202701") == 2
    assert svc._dates_cache.get("response") is not None
