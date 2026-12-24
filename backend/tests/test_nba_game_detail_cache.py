import asyncio
import json
from pathlib import Path

from app.domains.nba import game_detail as svc
from app.domains.nba.schemas_scoreboard import NbaScoreboardResponse

FIXTURES = Path(__file__).parent / "fixtures"


def _live_payload() -> dict:
    payload = json.loads((FIXTURES / "espn_nba_summary.json").read_text())
    payload["header"]["competitions"][0]["status"] = {
        "type": {
            "name": "STATUS_IN_PROGRESS",
            "state": "in",
            "shortDetail": "2:51 - 4th",
        }
    }
    return payload


def test_live_and_halftime_cache_ttl_is_six_seconds() -> None:
    live = svc.normalize_espn_summary(
        _live_payload(),
        espn_event_id="401810001",
        fetched_at="2026-10-15T17:30:00-04:00",
    )
    scheduled = svc.normalize_espn_summary(
        json.loads((FIXTURES / "espn_nba_summary.json").read_text()),
        espn_event_id="401810001",
        fetched_at="2026-10-15T17:30:00-04:00",
    )

    assert live.status == "live"
    assert svc.cache_ttl_seconds(live) == 6
    assert scheduled.status == "scheduled"
    assert svc.cache_ttl_seconds(scheduled) == 60


def test_simultaneous_requests_share_one_espn_fetch(monkeypatch) -> None:
    svc.clear_game_detail_cache()
    payload = _live_payload()
    calls = {"n": 0}

    async def counted_fetch(espn_event_id: str) -> dict:
        calls["n"] += 1
        await asyncio.sleep(0.05)
        return payload

    async def fake_scoreboard(date_et: str) -> NbaScoreboardResponse:
        return NbaScoreboardResponse(
            date=date_et,
            fetched_at="2026-10-20T19:30:00-04:00",
            games=[],
        )

    monkeypatch.setattr(svc, "fetch_espn_summary", counted_fetch)
    monkeypatch.setattr(svc, "get_scoreboard_for_date", fake_scoreboard)
    monkeypatch.setattr(svc, "read_cached_logs", lambda league: {"team_base": []})

    async def run_both():
        first, second = await asyncio.gather(
            svc.get_game_detail("401810001"),
            svc.get_game_detail("401810001"),
        )
        return first, second

    first, second = asyncio.run(run_both())
    assert calls["n"] == 1
    assert first.espn_event_id == second.espn_event_id == "401810001"
