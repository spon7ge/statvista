import asyncio
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

_REAL_ASYNC_CLIENT = httpx.AsyncClient

from app.domains.wnba.game_detail import clear_game_detail_cache, normalize_espn_summary
from app.domains.wnba.kalshi_prediction import (
    basketball_period_label,
    candle_price,
    canonical_wnba_abbrev,
    clear_kalshi_prediction_cache,
    espn_game_start_ts,
    espn_period_markers,
    fetch_kalshi_candles,
    get_kalshi_prediction,
    kalshi_event_parts,
    match_kalshi_event,
    team_market_ticker,
)
from app.domains.wnba.schemas_game_detail import GameDetailTeam, WnbaGameDetail
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
EVENT_ID = "401857099"
KICKOFF_ISO = "2026-07-30T23:00Z"
KICKOFF = datetime(2026, 7, 30, 23, 0, tzinfo=timezone.utc)
KICKOFF_TS = int(KICKOFF.timestamp())
EVENT_TICKER = "KXWNBAGAME-26JUL30MINTOR"
MIN_TICKER = f"{EVENT_TICKER}-MIN"
TOR_TICKER = f"{EVENT_TICKER}-TOR"
FIXTURE_NOW = datetime(2026, 7, 30, 20, 0, tzinfo=timezone.utc)
FIXTURE_NOW_TS = int(FIXTURE_NOW.timestamp())
OPEN_TS = int(datetime(2026, 7, 28, 16, 0, tzinfo=timezone.utc).timestamp())

client = TestClient(app)


def setup_function() -> None:
    clear_game_detail_cache()
    clear_kalshi_prediction_cache()


def _team(abbrev: str, name: str, team_id: str) -> GameDetailTeam:
    return GameDetailTeam(
        id=team_id,
        abbrev=abbrev,
        name=name,
        score=None,
        color="#000000",
    )


def live_detail(**overrides) -> WnbaGameDetail:
    payload = {"status": "live", "status_label": "Q2 6:12"}
    payload.update(overrides)
    return scheduled_detail(**payload)


LIVE_NOW = datetime(2026, 7, 30, 23, 35, tzinfo=timezone.utc)
Q1_START = "2026-07-30T23:05:00Z"
Q2_START = "2026-07-30T23:20:00Z"
Q1_START_TS = int(datetime(2026, 7, 30, 23, 5, tzinfo=timezone.utc).timestamp())
Q2_START_TS = int(datetime(2026, 7, 30, 23, 20, tzinfo=timezone.utc).timestamp())


def live_summary_payload(*, period: int = 2) -> dict:
    return {
        "plays": [
            {
                "id": "1",
                "period": {"number": 1},
                "clock": {"displayValue": "11:40"},
                "wallclock": Q1_START,
                "text": "tip",
            },
            {
                "id": "2",
                "period": {"number": 2},
                "clock": {"displayValue": "11:50"},
                "wallclock": Q2_START,
                "text": "q2",
            },
        ]
    }


def scheduled_detail(**overrides) -> WnbaGameDetail:
    payload = dict(
        espn_event_id=EVENT_ID,
        status="scheduled",
        status_label="Scheduled",
        venue="Target Center",
        kickoff=KICKOFF_ISO,
        away=_team("MIN", "Minnesota Lynx", "129153"),
        home=_team("TOR", "Toronto Tempo", "21"),
        fg_made=0,
        fg_attempted=0,
        latest_play=None,
        shots=[],
        plays=[],
        win_probability=None,
        matchup_prediction=None,
        projected_starters=None,
        season_leaders=None,
        injuries=None,
        box_score=None,
        fetched_at="2026-07-30T16:00:00-04:00",
    )
    payload.update(overrides)
    return WnbaGameDetail(**payload)


def _markets_payload() -> dict:
    return {
        "markets": [
            {
                "ticker": MIN_TICKER,
                "event_ticker": EVENT_TICKER,
                "open_time": "2026-07-28T16:00:00Z",
                "occurrence_datetime": KICKOFF_ISO,
            },
            {
                "ticker": TOR_TICKER,
                "event_ticker": EVENT_TICKER,
                "open_time": "2026-07-28T16:00:00Z",
                "occurrence_datetime": KICKOFF_ISO,
            },
        ]
    }


def _candle(ts: int, close: str) -> dict:
    return {
        "end_period_ts": ts,
        "price": {"close_dollars": close, "previous_dollars": None},
        "yes_bid": {"close_dollars": "0.40"},
        "yes_ask": {"close_dollars": "0.42"},
    }


class _KalshiHttp:
    def __init__(self) -> None:
        self.markets = _markets_payload()
        self.fail_markets = False
        self.fail_candles = False
        self.candle_requests: list[dict[str, str]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if parsed.path.endswith("/markets/candlesticks"):
            self.candle_requests.append(query)
            if self.fail_candles:
                return httpx.Response(500, json={"error": "kalshi down"})
            start_ts = int(query["start_ts"])
            end_ts = int(query["end_ts"])
            markets = []
            for ticker, close in ((MIN_TICKER, "0.62"), (TOR_TICKER, "0.39")):
                candles = [
                    _candle(ts, close)
                    for ts in range(max(start_ts, OPEN_TS), end_ts + 1, 3600)
                ]
                markets.append({"market_ticker": ticker, "candlesticks": candles})
            return httpx.Response(200, json={"markets": markets})
        if "/historical/" in parsed.path:
            return httpx.Response(404, json={"error": "not found"})
        if parsed.path.endswith("/markets"):
            if self.fail_markets:
                return httpx.Response(500, json={"error": "kalshi down"})
            if query.get("event_ticker"):
                return httpx.Response(200, json=self.markets)
            assert query.get("series_ticker") == "KXWNBAGAME"
            return httpx.Response(200, json=self.markets)
        return httpx.Response(404, json={"error": "not found"})


@pytest.fixture(autouse=True)
def _mock_prediction_io(monkeypatch: pytest.MonkeyPatch) -> _KalshiHttp:
    kalshi = _KalshiHttp()
    transport = httpx.MockTransport(kalshi.handler)

    class _Client(_REAL_ASYNC_CLIENT):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.httpx.AsyncClient",
        _Client,
    )
    async def fake_game_detail(espn_event_id: str) -> WnbaGameDetail:
        if espn_event_id != EVENT_ID:
            raise LookupError(espn_event_id)
        return scheduled_detail()

    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        fake_game_detail,
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload()),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction._utc_now",
        lambda: FIXTURE_NOW,
    )
    return kalshi


def test_espn_summary_exposes_kickoff() -> None:
    payload = json.loads((FIXTURES / "espn_wnba_summary.json").read_text())
    detail = normalize_espn_summary(
        payload,
        espn_event_id="401857098",
        fetched_at="2026-08-10T00:00:00-04:00",
    )
    assert detail.kickoff == "2026-08-10T02:00Z"


def test_kalshi_event_parts_parse_two_and_three_letter_wnba_codes() -> None:
    assert kalshi_event_parts("KXWNBAGAME-26OCT31ATLGS") == (
        date(2026, 10, 31),
        "ATL",
        "GS",
    )
    assert kalshi_event_parts("KXWNBAGAME-26OCT09GSLV") == (
        date(2026, 10, 9),
        "GS",
        "LV",
    )
    assert kalshi_event_parts("KXWNBAGAME-26SEP24TORCONN") == (
        date(2026, 9, 24),
        "TOR",
        "CONN",
    )
    assert kalshi_event_parts("KXWNBAGAME-26SEP22CONNWSH") == (
        date(2026, 9, 22),
        "CONN",
        "WSH",
    )
    assert kalshi_event_parts("KXWNBAGAME-26SEP18NYMIN") == (
        date(2026, 9, 18),
        "NY",
        "MIN",
    )


def test_aliases_map_espn_and_kalshi_wnba_abbreviations() -> None:
    assert canonical_wnba_abbrev("GS") == "GS"
    assert canonical_wnba_abbrev("GSV") == "GS"
    assert canonical_wnba_abbrev("NY") == "NY"
    assert canonical_wnba_abbrev("NYL") == "NY"
    assert canonical_wnba_abbrev("LV") == "LV"
    assert canonical_wnba_abbrev("LVA") == "LV"
    assert canonical_wnba_abbrev("LA") == "LA"
    assert canonical_wnba_abbrev("LAS") == "LA"
    assert canonical_wnba_abbrev("PHX") == "PHX"
    assert canonical_wnba_abbrev("PHO") == "PHX"
    assert canonical_wnba_abbrev("CONN") == "CONN"
    assert canonical_wnba_abbrev("CON") == "CONN"
    assert canonical_wnba_abbrev("WSH") == "WSH"
    assert canonical_wnba_abbrev("WAS") == "WSH"
    assert canonical_wnba_abbrev("PDX") == "PDX"
    assert canonical_wnba_abbrev("POR") == "PDX"


def test_mintor_fixture_maps_to_kalshi_event() -> None:
    matched = match_kalshi_event(
        away="MIN",
        home="TOR",
        kickoff=KICKOFF,
        events=[{"event_ticker": EVENT_TICKER, "markets": []}],
    )
    assert matched["event_ticker"] == EVENT_TICKER
    assert team_market_ticker(EVENT_TICKER, "MIN") == MIN_TICKER
    assert team_market_ticker(EVENT_TICKER, "GSV") == f"{EVENT_TICKER}-GS"


def test_espn_gs_matches_kalshi_gs_event() -> None:
    matched = match_kalshi_event(
        away="GSV",
        home="ATL",
        kickoff=datetime(2026, 10, 29, 23, 0, tzinfo=timezone.utc),
        events=[{"event_ticker": "KXWNBAGAME-26OCT29GSATL", "markets": []}],
    )
    assert matched["event_ticker"] == "KXWNBAGAME-26OCT29GSATL"


def test_kalshi_prediction_route_404_for_invalid_id() -> None:
    response = client.get("/api/wnba/games/bad-id/kalshi-prediction")
    assert response.status_code == 404
    assert response.json()["detail"] == "Game not found"
    assert response.headers["cache-control"] == "no-store"


def test_kalshi_prediction_route_502_when_espn_fails() -> None:
    with patch(
        "app.domains.wnba.routes.get_kalshi_prediction",
        new=AsyncMock(side_effect=RuntimeError("espn down")),
    ):
        response = client.get(f"/api/wnba/games/{EVENT_ID}/kalshi-prediction")
    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"


def test_live_game_returns_ingame_timeline_and_started_period_markers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.timeline[0].ts >= Q1_START_TS
    assert [marker.label for marker in payload.period_markers] == ["Q1", "Q2"]
    assert payload.period_markers[0].start_ts == Q1_START_TS
    assert payload.period_markers[1].start_ts == Q2_START_TS
    assert payload.timeline[0].clock == "Q1 11:40"
    assert any(point.clock == "Q2 11:50" for point in payload.timeline)


def test_live_q2_omits_later_period_markers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert "Q3" not in [marker.label for marker in payload.period_markers]
    assert "Q4" not in [marker.label for marker in payload.period_markers]


def test_live_missing_wallclock_returns_timeline_and_empty_markers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    summary = live_summary_payload()
    for play in summary["plays"]:
        play.pop("wallclock", None)
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=summary),
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.timeline
    assert payload.timeline[0].ts >= KICKOFF_TS
    assert payload.period_markers == []


def test_scheduled_prediction_still_freezes_at_kickoff_and_has_empty_markers() -> None:
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.period_markers == []
    assert payload.timeline[-1].ts <= KICKOFF_TS


def test_final_game_matches_closed_markets(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    closed = _markets_payload()

    def handler(request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if "/historical/" in parsed.path:
            return httpx.Response(200, json={"markets": []})
        if parsed.path.endswith("/markets"):
            if query.get("event_ticker") == EVENT_TICKER:
                return httpx.Response(200, json=closed)
            if query.get("status") == "open":
                return httpx.Response(200, json={"markets": []})
            return httpx.Response(200, json={"markets": []})
        return _mock_prediction_io.handler(request)

    transport = httpx.MockTransport(handler)

    class _Client(_REAL_ASYNC_CLIENT):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr("app.domains.wnba.kalshi_prediction.httpx.AsyncClient", _Client)
    final = live_detail(status="final", status_label="Final")
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=final),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction._utc_now",
        lambda: datetime(2026, 7, 31, 1, 10, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline


def test_live_request_does_not_join_inflight_pregame_refresh(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    started = asyncio.Event()
    release = asyncio.Event()
    status = {"value": "scheduled"}

    async def detail_for(_espn_event_id: str):
        if status["value"] == "live":
            return live_detail()
        return scheduled_detail()

    async def gated_candles(*args, **kwargs):
        if not release.is_set() and status["value"] == "scheduled":
            started.set()
            await release.wait()
        return await fetch_kalshi_candles(*args, **kwargs)

    async def run_race():
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction.get_game_detail",
            detail_for,
        )
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
            AsyncMock(return_value=live_summary_payload(period=2)),
        )
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction.fetch_kalshi_candles",
            gated_candles,
        )
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction._utc_now",
            lambda: LIVE_NOW if status["value"] == "live" else FIXTURE_NOW,
        )
        scheduled_task = asyncio.create_task(get_kalshi_prediction(EVENT_ID))
        await started.wait()
        status["value"] = "live"
        live_payload = await asyncio.wait_for(get_kalshi_prediction(EVENT_ID), timeout=1)
        release.set()
        scheduled_payload = await scheduled_task
        return live_payload, scheduled_payload

    live_payload, scheduled_payload = asyncio.run(run_race())
    assert live_payload.unavailable_reason is None
    assert live_payload.timeline
    assert live_payload.timeline[0].ts >= Q1_START_TS
    assert live_payload.period_markers
    assert scheduled_payload.timeline[-1].ts <= KICKOFF_TS


def test_halftime_uses_ingame_kalshi_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail(status="halftime", status_label="Halftime")),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.timeline[0].ts >= Q1_START_TS
    assert [marker.label for marker in payload.period_markers] == ["Q1", "Q2"]


def test_live_success_is_cached_for_sixty_seconds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = {"value": LIVE_NOW}
    candle_calls = {"n": 0}

    async def counted_candles(*args, **kwargs):
        candle_calls["n"] += 1
        return await fetch_kalshi_candles(*args, **kwargs)

    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_kalshi_candles",
        counted_candles,
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: now["value"])
    first = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert first.unavailable_reason is None
    first_calls = candle_calls["n"]
    now["value"] = LIVE_NOW + timedelta(seconds=30)
    second = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert second.timeline == first.timeline
    assert candle_calls["n"] == first_calls
    now["value"] = LIVE_NOW + timedelta(seconds=61)
    third = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert third.unavailable_reason is None
    assert candle_calls["n"] > first_calls


def test_status_change_from_scheduled_to_live_evicts_pregame_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scheduled = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert scheduled.unavailable_reason is None
    assert scheduled.timeline[-1].ts <= KICKOFF_TS
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    live = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert live.unavailable_reason is None
    assert live.timeline
    assert live.timeline[0].ts >= Q1_START_TS
    assert live.timeline != scheduled.timeline


def test_final_game_falls_back_to_settled_markets(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    settled = _markets_payload()

    def handler(request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if "/historical/" in parsed.path:
            return httpx.Response(200, json={"markets": []})
        if parsed.path.endswith("/markets"):
            if query.get("status") == "settled":
                return httpx.Response(429, json={"error": "too many requests"})
            if query.get("status") in {"open", "closed"}:
                return httpx.Response(200, json={"markets": []})
            if query.get("event_ticker") == EVENT_TICKER:
                return httpx.Response(200, json=settled)
            return httpx.Response(200, json={"markets": []})
        return _mock_prediction_io.handler(request)

    transport = httpx.MockTransport(handler)

    class _Client(_REAL_ASYNC_CLIENT):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr("app.domains.wnba.kalshi_prediction.httpx.AsyncClient", _Client)
    final = live_detail(status="final", status_label="Final")
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=final),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction._utc_now",
        lambda: datetime(2026, 7, 31, 1, 10, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline


def test_live_espn_summary_failure_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(side_effect=RuntimeError("espn down")),
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    with pytest.raises(RuntimeError, match="espn down"):
        asyncio.run(get_kalshi_prediction(EVENT_ID))
    response = client.get(f"/api/wnba/games/{EVENT_ID}/kalshi-prediction")
    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"


def test_live_kalshi_timeout_does_not_include_espn_summary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def slow_summary(_espn_event_id: str) -> dict:
        await asyncio.sleep(0.35)
        return live_summary_payload(period=2)

    monkeypatch.setattr("app.domains.wnba.kalshi_prediction.KALSHI_TIMEOUT_SECONDS", 0.2)
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        slow_summary,
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.timeline[0].ts >= Q1_START_TS


def test_basketball_period_label_uses_quarters_then_overtime() -> None:
    assert basketball_period_label(1) == "Q1"
    assert basketball_period_label(4) == "Q4"
    assert basketball_period_label(5) == "OT"
    assert basketball_period_label(6) == "OT2"


def test_espn_period_markers_use_first_wallclock_of_each_started_period() -> None:
    payload = {
        "plays": [
            {"period": {"number": 1}, "wallclock": "2026-07-30T23:05:00Z"},
            {"period": {"number": 1}, "wallclock": "2026-07-30T23:06:00Z"},
            {"period": {"number": 2}, "wallclock": "2026-07-30T23:20:00Z"},
        ]
    }
    assert espn_period_markers(payload) == [
        {"label": "Q1", "start_ts": Q1_START_TS},
        {"label": "Q2", "start_ts": Q2_START_TS},
    ]


def test_espn_period_markers_empty_without_wallclock() -> None:
    payload = {"plays": [{"period": {"number": 1}, "clock": {"displayValue": "11:40"}}]}
    assert espn_period_markers(payload) == []


def test_espn_game_start_falls_back_to_kickoff() -> None:
    assert espn_game_start_ts({"plays": []}, KICKOFF_TS) == KICKOFF_TS


def test_empty_payload_includes_period_markers() -> None:
    from app.domains.wnba.kalshi_prediction import _empty_payload

    payload = _empty_payload(scheduled_detail(), reason="no_market")
    assert payload.period_markers == []


def test_no_open_market_returns_no_market(_mock_prediction_io: _KalshiHttp) -> None:
    _mock_prediction_io.markets = {"markets": []}
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason == "no_market"
    assert payload.timeline == []


def test_scheduled_prediction_returns_kalshi_timeline() -> None:
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.espn_event_id == EVENT_ID
    assert payload.source_label == "Kalshi"
    assert payload.kickoff == KICKOFF_ISO
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.away_win_pct == 62
    assert payload.home_win_pct == 39
    assert payload.timeline[-1].ts == FIXTURE_NOW_TS


def test_final_game_uses_historical_markets_and_candles(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    historical = _markets_payload()

    def handler(request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if parsed.path.endswith("/historical/markets"):
            if query.get("event_ticker") == EVENT_TICKER:
                return httpx.Response(200, json=historical)
            return httpx.Response(200, json={"markets": []})
        if "/historical/markets/" in parsed.path and parsed.path.endswith("/candlesticks"):
            ticker = parsed.path.split("/historical/markets/")[-1].split("/")[0]
            start_ts = int(query["start_ts"])
            end_ts = int(query["end_ts"])
            close = "0.62" if ticker == MIN_TICKER else "0.39"
            candles = [
                _candle(ts, close)
                for ts in range(max(start_ts, Q1_START_TS), end_ts + 1, 60)
            ]
            return httpx.Response(200, json={"ticker": ticker, "candlesticks": candles})
        if parsed.path.endswith("/markets"):
            return httpx.Response(200, json={"markets": []})
        if parsed.path.endswith("/markets/candlesticks"):
            return httpx.Response(200, json={"markets": []})
        return _mock_prediction_io.handler(request)

    transport = httpx.MockTransport(handler)

    class _Client(_REAL_ASYNC_CLIENT):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr("app.domains.wnba.kalshi_prediction.httpx.AsyncClient", _Client)
    final = live_detail(status="final", status_label="Final")
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=final),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction._utc_now",
        lambda: datetime(2026, 7, 31, 1, 10, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.period_markers


def test_candle_price_reads_historical_close_fields() -> None:
    assert candle_price({"price": {"close": "0.38", "previous": "0.37"}}) == 0.38
    assert candle_price({
        "price": {"close": None, "previous": None},
        "yes_bid": {"close": "0.48"},
        "yes_ask": {"close": "0.52"},
    }) == 0.50


def test_late_pregame_refresh_does_not_replace_live_cache(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    started = asyncio.Event()
    release = asyncio.Event()
    status = {"value": "scheduled"}

    async def detail_for(_espn_event_id: str):
        if status["value"] == "live":
            return live_detail()
        return scheduled_detail()

    from app.domains.wnba.kalshi_prediction import _load_kalshi_prediction

    async def gated_load(detail):
        if detail.status == "scheduled" and not release.is_set():
            started.set()
            await release.wait()
        return await _load_kalshi_prediction(detail)

    async def run_race():
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction.get_game_detail",
            detail_for,
        )
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
            AsyncMock(return_value=live_summary_payload(period=2)),
        )
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction._load_kalshi_prediction",
            gated_load,
        )
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction._utc_now",
            lambda: LIVE_NOW if status["value"] == "live" else FIXTURE_NOW,
        )
        scheduled_task = asyncio.create_task(get_kalshi_prediction(EVENT_ID))
        await started.wait()
        status["value"] = "live"
        live_payload = await asyncio.wait_for(get_kalshi_prediction(EVENT_ID), timeout=1)
        release.set()
        scheduled_payload = await scheduled_task
        _mock_prediction_io.fail_candles = True
        cached_live = await get_kalshi_prediction(EVENT_ID)
        return live_payload, scheduled_payload, cached_live

    live_payload, scheduled_payload, cached_live = asyncio.run(run_race())
    assert live_payload.unavailable_reason is None
    assert live_payload.timeline
    assert live_payload.timeline[0].ts >= Q1_START_TS
    assert live_payload.period_markers
    assert scheduled_payload.timeline[-1].ts <= KICKOFF_TS
    assert cached_live.unavailable_reason is None
    assert cached_live.timeline == live_payload.timeline
    assert cached_live.period_markers == live_payload.period_markers
    assert cached_live.timeline[0].ts >= Q1_START_TS


def test_scheduled_write_during_live_espn_fetch_is_not_served_as_live(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    scheduled_started = asyncio.Event()
    scheduled_release = asyncio.Event()
    espn_started = asyncio.Event()
    espn_release = asyncio.Event()
    status = {"value": "scheduled"}

    async def detail_for(_espn_event_id: str):
        if status["value"] == "live":
            return live_detail()
        return scheduled_detail()

    from app.domains.wnba.kalshi_prediction import _load_kalshi_prediction

    async def gated_load(detail):
        if detail.status == "scheduled" and not scheduled_release.is_set():
            scheduled_started.set()
            await scheduled_release.wait()
        return await _load_kalshi_prediction(detail)

    async def gated_summary(_espn_event_id: str) -> dict:
        espn_started.set()
        await espn_release.wait()
        return live_summary_payload(period=2)

    async def run_race():
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction.get_game_detail",
            detail_for,
        )
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
            gated_summary,
        )
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction._load_kalshi_prediction",
            gated_load,
        )
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction._utc_now",
            lambda: LIVE_NOW if status["value"] == "live" else FIXTURE_NOW,
        )
        scheduled_task = asyncio.create_task(get_kalshi_prediction(EVENT_ID))
        await scheduled_started.wait()
        status["value"] = "live"
        live_task = asyncio.create_task(get_kalshi_prediction(EVENT_ID))
        await espn_started.wait()
        scheduled_release.set()
        scheduled_payload = await scheduled_task
        _mock_prediction_io.fail_candles = True
        espn_release.set()
        live_payload = await live_task
        _mock_prediction_io.fail_candles = False
        monkeypatch.setattr(
            "app.domains.wnba.kalshi_prediction._utc_now",
            lambda: LIVE_NOW + timedelta(seconds=16),
        )
        recovered_live = await get_kalshi_prediction(EVENT_ID)
        return scheduled_payload, live_payload, recovered_live

    scheduled_payload, live_payload, recovered_live = asyncio.run(run_race())
    assert scheduled_payload.timeline
    assert scheduled_payload.timeline[-1].ts <= KICKOFF_TS
    assert live_payload.unavailable_reason == "kalshi_error" or (
        live_payload.timeline and live_payload.timeline[0].ts >= Q1_START_TS
    )
    assert not (
        live_payload.unavailable_reason is None
        and live_payload.timeline
        and live_payload.timeline[-1].ts <= KICKOFF_TS
    )
    assert recovered_live.unavailable_reason is None
    assert recovered_live.timeline
    assert recovered_live.timeline[0].ts >= Q1_START_TS
    assert recovered_live.period_markers


def test_live_q1_marker_survives_when_first_candle_is_next_minute(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    q1_start = datetime(2026, 7, 30, 23, 5, 17, tzinfo=timezone.utc)
    first_candle = int(datetime(2026, 7, 30, 23, 6, tzinfo=timezone.utc).timestamp())
    original = _mock_prediction_io.handler

    def handler(request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if parsed.path.endswith("/markets/candlesticks"):
            start_ts = int(query["start_ts"])
            end_ts = int(query["end_ts"])
            markets = []
            for ticker, close in ((MIN_TICKER, "0.62"), (TOR_TICKER, "0.39")):
                candles = [
                    _candle(ts, close)
                    for ts in range(max(start_ts, first_candle), end_ts + 1, 60)
                ]
                markets.append({"market_ticker": ticker, "candlesticks": candles})
            return httpx.Response(200, json={"markets": markets})
        return original(request)

    transport = httpx.MockTransport(handler)

    class _Client(_REAL_ASYNC_CLIENT):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    summary = live_summary_payload(period=2)
    summary["plays"][0]["wallclock"] = q1_start.strftime("%Y-%m-%dT%H:%M:%SZ")
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction.httpx.AsyncClient", _Client)
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=summary),
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.timeline
    assert payload.timeline[0].ts == first_candle
    assert payload.period_markers
    assert payload.period_markers[0].label == "Q1"
    assert payload.period_markers[0].start_ts == int(q1_start.timestamp())


def test_failed_refresh_returns_last_success(monkeypatch: pytest.MonkeyPatch) -> None:
    first = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert first.unavailable_reason is None
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction._utc_now",
        lambda: FIXTURE_NOW + timedelta(seconds=61),
    )
    with patch(
        "app.domains.wnba.kalshi_prediction.fetch_kalshi_candles",
        new=AsyncMock(side_effect=TimeoutError("kalshi")),
    ):
        second = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert second.timeline == first.timeline
    assert second.as_of == first.as_of


def test_simultaneous_requests_share_one_kalshi_fetch() -> None:
    calls = {"n": 0}

    async def counted_fetch(*args, **kwargs):
        calls["n"] += 1
        await asyncio.sleep(0.05)
        return await fetch_kalshi_candles(*args, **kwargs)

    async def run_both():
        with patch(
            "app.domains.wnba.kalshi_prediction.fetch_kalshi_candles",
            new=counted_fetch,
        ):
            await asyncio.gather(
                get_kalshi_prediction(EVENT_ID),
                get_kalshi_prediction(EVENT_ID),
            )

    asyncio.run(run_both())
    assert calls["n"] == 1


def test_kalshi_error_without_cache_returns_empty_payload(
    _mock_prediction_io: _KalshiHttp,
) -> None:
    _mock_prediction_io.fail_markets = True
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason == "kalshi_error"
    assert payload.timeline == []
    assert payload.as_of is None
    response = client.get(f"/api/wnba/games/{EVENT_ID}/kalshi-prediction")
    assert response.status_code == 200
    assert response.json()["unavailable_reason"] == "kalshi_error"


def test_final_success_is_cached_for_fifteen_minutes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    final_now = datetime(2026, 7, 31, 1, 10, tzinfo=timezone.utc)
    now = {"value": final_now}
    candle_calls = {"n": 0}

    async def counted_candles(*args, **kwargs):
        candle_calls["n"] += 1
        return await fetch_kalshi_candles(*args, **kwargs)

    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_kalshi_candles",
        counted_candles,
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail(status="final", status_label="Final")),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: now["value"])
    first = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert first.unavailable_reason is None
    first_calls = candle_calls["n"]
    now["value"] = final_now + timedelta(minutes=14)
    second = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert second.timeline == first.timeline
    assert candle_calls["n"] == first_calls
    now["value"] = final_now + timedelta(minutes=16)
    third = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert third.unavailable_reason is None
    assert candle_calls["n"] > first_calls


def test_final_historical_candlestick_404_returns_no_prices(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    original = _mock_prediction_io.handler

    def handler(request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        if parsed.path.endswith("/markets/candlesticks"):
            return httpx.Response(200, json={"markets": []})
        if "/historical/markets/" in parsed.path and parsed.path.endswith("/candlesticks"):
            return httpx.Response(404, json={"error": "not found"})
        return original(request)

    transport = httpx.MockTransport(handler)

    class _Client(_REAL_ASYNC_CLIENT):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr("app.domains.wnba.kalshi_prediction.httpx.AsyncClient", _Client)
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail(status="final", status_label="Final")),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction._utc_now",
        lambda: datetime(2026, 7, 31, 1, 10, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason == "no_prices"
    assert payload.timeline == []


def test_failed_halftime_fetch_keeps_live_chart(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    live = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert live.unavailable_reason is None
    assert live.timeline
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail(status="halftime", status_label="Halftime")),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction._utc_now",
        lambda: LIVE_NOW + timedelta(seconds=61),
    )
    _mock_prediction_io.fail_candles = True
    halftime = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert halftime.unavailable_reason is None
    assert halftime.timeline == live.timeline
    assert halftime.as_of == live.as_of


def test_final_candle_fetch_caps_at_thirty_six_hours(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    final_now = datetime(2026, 8, 1, 16, 0, tzinfo=timezone.utc)
    cap_ts = Q1_START_TS + 36 * 60 * 60
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail(status="final", status_label="Final")),
    )
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr("app.domains.wnba.kalshi_prediction._utc_now", lambda: final_now)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert _mock_prediction_io.candle_requests
    max_end = max(int(request["end_ts"]) for request in _mock_prediction_io.candle_requests)
    assert max_end <= cap_ts
    assert max_end > Q1_START_TS + 12 * 60 * 60
    assert max_end < int(final_now.timestamp())


def test_failure_is_remembered_from_when_a_slow_attempt_ended(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = {"now": FIXTURE_NOW, "tries": 0}
    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction._utc_now", lambda: clock["now"]
    )

    async def times_out(_detail):
        clock["tries"] += 1
        clock["now"] += timedelta(seconds=20)
        raise TimeoutError("kalshi")

    monkeypatch.setattr(
        "app.domains.wnba.kalshi_prediction._load_kalshi_prediction", times_out
    )
    first = asyncio.run(get_kalshi_prediction(EVENT_ID))
    clock["now"] += timedelta(seconds=14)
    second = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert first.unavailable_reason == second.unavailable_reason == "kalshi_error"
    assert clock["tries"] == 1
    clock["now"] += timedelta(seconds=2)
    asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert clock["tries"] == 2
