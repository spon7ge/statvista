import asyncio
import json
from pathlib import Path

from app.domains.wnba import game_detail as svc

FIXTURES = Path(__file__).parent / "fixtures"


def test_live_cache_ttl_is_six_seconds() -> None:
    payload = json.loads((FIXTURES / "espn_wnba_summary.json").read_text())
    live = svc.normalize_espn_summary(
        payload,
        espn_event_id="401857098",
        fetched_at="2026-08-10T02:00:00Z",
    )

    assert live.status == "live"
    assert svc.cache_ttl_seconds(live) == 6


def test_simultaneous_requests_share_one_espn_fetch(monkeypatch) -> None:
    svc.clear_game_detail_cache()
    payload = json.loads((FIXTURES / "espn_wnba_summary.json").read_text())
    calls = {"n": 0}

    async def counted_fetch(espn_event_id: str) -> dict:
        calls["n"] += 1
        await asyncio.sleep(0.05)
        return payload

    monkeypatch.setattr(svc, "fetch_espn_summary", counted_fetch)

    async def run_both():
        first, second = await asyncio.gather(
            svc.get_game_detail("401857098"),
            svc.get_game_detail("401857098"),
        )
        return first, second

    first, second = asyncio.run(run_both())
    assert calls["n"] == 1
    assert first.espn_event_id == second.espn_event_id == "401857098"
