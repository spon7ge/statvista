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

from app.domains.mlb.game_detail import normalize_mlb_live_feed
from app.domains.mlb.kalshi_prediction import (
    KALSHI_FINAL_TIMEOUT_SECONDS,
    _delayed_event_tickers,
    _same_day_event_tickers,
    candle_price,
    canonical_mlb_kalshi_abbrev,
    clear_kalshi_prediction_cache,
    fetch_kalshi_candles,
    get_kalshi_prediction,
    kalshi_event_parts,
    match_kalshi_event,
    mlb_clock_samples,
    mlb_game_start_ts,
    mlb_inning_markers,
    team_market_ticker,
)
from app.domains.mlb.schemas_game_detail import MlbGameDetail, MlbGameDetailTeam
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
GAME_PK = "824999"
START_ISO = "2026-08-04T19:40:00Z"
START = datetime(2026, 8, 4, 19, 40, tzinfo=timezone.utc)
EVENT_TICKER = "KXMLBGAME-26AUG041540WSHPHI"
WSH_TICKER = f"{EVENT_TICKER}-WSH"
PHI_TICKER = f"{EVENT_TICKER}-PHI"
FIXTURE_NOW = datetime(2026, 8, 4, 16, 0, tzinfo=timezone.utc)
FIXTURE_NOW_TS = int(FIXTURE_NOW.timestamp())
OPEN_TS = int(datetime(2026, 8, 2, 16, 0, tzinfo=timezone.utc).timestamp())
START_TS = int(START.timestamp())
LIVE_NOW = datetime(2026, 8, 4, 20, 30, tzinfo=timezone.utc)
INNING_1_START = datetime(2026, 8, 4, 19, 45, tzinfo=timezone.utc)
INNING_2_START = datetime(2026, 8, 4, 20, 10, tzinfo=timezone.utc)
INNING_1_START_TS = int(INNING_1_START.timestamp())
INNING_2_START_TS = int(INNING_2_START.timestamp())
ESPN_EVENT_ID = "401696123"

client = TestClient(app)


def setup_function() -> None:
    clear_kalshi_prediction_cache()


def _team(abbrev: str, name: str, team_id: str) -> MlbGameDetailTeam:
    return MlbGameDetailTeam(
        id=team_id,
        abbrev=abbrev,
        name=name,
        score=None,
        color="#000000",
    )


def live_detail(**overrides) -> MlbGameDetail:
    payload = dict(status="live", status_label="Top 2nd")
    payload.update(overrides)
    return scheduled_detail(**payload)


def live_feed_payload(*, with_start_times: bool = True, through_inning: int = 2) -> dict:
    plays = [
        {"about": {"inning": 1, "halfInning": "top"}},
        {"about": {"inning": 1, "halfInning": "bottom"}},
    ]
    if through_inning >= 2:
        plays.append({"about": {"inning": 2, "halfInning": "top"}})
    if with_start_times:
        plays[0]["about"]["startTime"] = "2026-08-04T19:45:00Z"
        plays[1]["about"]["startTime"] = "2026-08-04T19:58:00Z"
        if through_inning >= 2:
            plays[2]["about"]["startTime"] = "2026-08-04T20:10:00Z"
    return {"liveData": {"plays": {"allPlays": plays}}}


def espn_live_summary(*, with_wallclock: bool = True) -> dict:
    plays = [
        {"period": {"number": 1, "type": "Top"}},
        {"period": {"number": 2, "type": "Top"}},
    ]
    if with_wallclock:
        plays[0]["wallclock"] = "2026-08-04T19:46:00Z"
        plays[1]["wallclock"] = "2026-08-04T20:11:00Z"
    return {"plays": plays}


def scheduled_detail(**overrides) -> MlbGameDetail:
    payload = dict(
        mlb_game_pk=GAME_PK,
        status="scheduled",
        status_label="3:40 PM ET",
        venue="Citizens Bank Park",
        start_time=START_ISO,
        game_date="2026-08-04",
        game_number=1,
        away=_team("WSH", "Washington Nationals", "120"),
        home=_team("PHI", "Philadelphia Phillies", "143"),
        sources=["mlb_stats_api"],
        fetched_at="2026-08-04T16:00:00Z",
    )
    payload.update(overrides)
    return MlbGameDetail(**payload)


def _markets_payload() -> dict:
    return {
        "markets": [
            {
                "ticker": WSH_TICKER,
                "event_ticker": EVENT_TICKER,
                "open_time": "2026-08-02T16:00:00Z",
                "occurrence_datetime": START_ISO,
            },
            {
                "ticker": PHI_TICKER,
                "event_ticker": EVENT_TICKER,
                "open_time": "2026-08-02T16:00:00Z",
                "occurrence_datetime": START_ISO,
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
        self.candle_requests: list[dict[str, str]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if parsed.path.endswith("/markets/candlesticks"):
            self.candle_requests.append(query)
            start_ts = int(query["start_ts"])
            end_ts = int(query["end_ts"])
            markets = []
            for ticker, close in ((WSH_TICKER, "0.41"), (PHI_TICKER, "0.60")):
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
            assert query.get("series_ticker") == "KXMLBGAME"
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
        "app.domains.mlb.kalshi_prediction.httpx.AsyncClient",
        _Client,
    )

    async def fake_game_detail(game_pk: str) -> MlbGameDetail:
        if game_pk != GAME_PK:
            raise LookupError(game_pk)
        return scheduled_detail()

    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        fake_game_detail,
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._utc_now",
        lambda: FIXTURE_NOW,
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.resolve_espn_event_id",
        AsyncMock(return_value=ESPN_EVENT_ID),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_espn_mlb_summary",
        AsyncMock(return_value=espn_live_summary()),
    )
    return kalshi


def test_normalize_live_feed_exposes_start_time_and_game_number() -> None:
    payload = json.loads((FIXTURES / "mlb_statsapi_live_feed.json").read_text())
    detail = normalize_mlb_live_feed(
        payload,
        game_pk="776543",
        fetched_at="2026-08-02T18:00:00+00:00",
    )
    assert detail.start_time == "2026-08-02T23:20:00Z"
    assert detail.game_number == 1


def test_kalshi_event_parts_parse_time_and_two_or_three_letter_codes() -> None:
    assert kalshi_event_parts("KXMLBGAME-26OCT282000MILTB") == (
        date(2026, 10, 28),
        20,
        0,
        "MIL",
        "TB",
        None,
    )
    assert kalshi_event_parts("KXMLBGAME-26OCT151800TBCLE") == (
        date(2026, 10, 15),
        18,
        0,
        "TB",
        "CLE",
        None,
    )
    assert kalshi_event_parts("KXMLBGAME-26SEP251605BALNYYG1") == (
        date(2026, 9, 25),
        16,
        5,
        "BAL",
        "NYY",
        1,
    )
    assert kalshi_event_parts("KXMLBGAME-26SEP251905BALNYYG2") == (
        date(2026, 9, 25),
        19,
        5,
        "BAL",
        "NYY",
        2,
    )
    assert kalshi_event_parts("KXMLBGAME-26OCT072200MILSD") == (
        date(2026, 10, 7),
        22,
        0,
        "MIL",
        "SD",
        None,
    )


def test_aliases_map_statsapi_and_kalshi_mlb_abbreviations() -> None:
    assert canonical_mlb_kalshi_abbrev("AZ") == "ARI"
    assert canonical_mlb_kalshi_abbrev("ARI") == "ARI"
    assert canonical_mlb_kalshi_abbrev("WAS") == "WSH"
    assert canonical_mlb_kalshi_abbrev("WSH") == "WSH"
    assert canonical_mlb_kalshi_abbrev("OAK") == "ATH"
    assert canonical_mlb_kalshi_abbrev("ATH") == "ATH"
    assert canonical_mlb_kalshi_abbrev("CHW") == "CWS"
    assert canonical_mlb_kalshi_abbrev("CWS") == "CWS"


def test_wshphi_fixture_maps_to_kalshi_event() -> None:
    matched = match_kalshi_event(
        away="WSH",
        home="PHI",
        start_time=START,
        events=[{"event_ticker": EVENT_TICKER, "markets": []}],
    )
    assert matched["event_ticker"] == EVENT_TICKER
    assert team_market_ticker(EVENT_TICKER, "WAS") == WSH_TICKER
    assert team_market_ticker(EVENT_TICKER, "AZ") == f"{EVENT_TICKER}-ARI"


def test_doubleheader_picks_matching_game_number() -> None:
    matched = match_kalshi_event(
        away="BAL",
        home="NYY",
        start_time=datetime(2026, 9, 25, 23, 5, tzinfo=timezone.utc),
        game_number=2,
        events=[
            {"event_ticker": "KXMLBGAME-26SEP251605BALNYYG1", "markets": []},
            {"event_ticker": "KXMLBGAME-26SEP251905BALNYYG2", "markets": []},
        ],
    )
    assert matched["event_ticker"] == "KXMLBGAME-26SEP251905BALNYYG2"


def test_postponed_game_matches_original_kalshi_date_within_three_days() -> None:
    matched = match_kalshi_event(
        away="TB",
        home="CLE",
        start_time=datetime(2026, 10, 17, 22, 0, tzinfo=timezone.utc),
        events=[{"event_ticker": "KXMLBGAME-26OCT161800TBCLE", "markets": []}],
    )
    assert matched["event_ticker"] == "KXMLBGAME-26OCT161800TBCLE"


def test_kalshi_prediction_route_404_for_invalid_id() -> None:
    response = client.get("/api/mlb/games/bad-id/kalshi-prediction")
    assert response.status_code == 404
    assert response.json()["detail"] == "Game not found"
    assert response.headers["cache-control"] == "no-store"


def test_kalshi_prediction_route_502_when_statsapi_fails() -> None:
    with patch(
        "app.domains.mlb.routes.get_kalshi_prediction",
        new=AsyncMock(side_effect=RuntimeError("statsapi down")),
    ):
        response = client.get(f"/api/mlb/games/{GAME_PK}/kalshi-prediction")
    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"


def test_mlb_inning_markers_use_first_top_start_time() -> None:
    feed = {
        "liveData": {
            "plays": {
                "allPlays": [
                    {"about": {"inning": 1, "halfInning": "top", "startTime": "2026-08-02T23:25:00Z"}},
                    {"about": {"inning": 1, "halfInning": "bottom", "startTime": "2026-08-02T23:40:00Z"}},
                    {"about": {"inning": 2, "halfInning": "top", "startTime": "2026-08-02T23:55:00Z"}},
                ]
            }
        }
    }
    assert mlb_inning_markers(feed) == [
        {"label": "1", "start_ts": int(datetime(2026, 8, 2, 23, 25, tzinfo=timezone.utc).timestamp())},
        {"label": "2", "start_ts": int(datetime(2026, 8, 2, 23, 55, tzinfo=timezone.utc).timestamp())},
    ]


def test_mlb_clock_samples_use_half_inning_and_start_time() -> None:
    assert mlb_clock_samples(live_feed_payload()) == [
        (int(datetime(2026, 8, 4, 19, 45, tzinfo=timezone.utc).timestamp()), "Top 1"),
        (int(datetime(2026, 8, 4, 19, 58, tzinfo=timezone.utc).timestamp()), "Bot 1"),
        (int(datetime(2026, 8, 4, 20, 10, tzinfo=timezone.utc).timestamp()), "Top 2"),
    ]


def test_mlb_game_start_uses_earliest_start_time() -> None:
    feed = live_feed_payload()
    assert mlb_game_start_ts(feed, START_TS) == INNING_1_START_TS


def test_mlb_game_start_falls_back_to_first_pitch() -> None:
    assert mlb_game_start_ts(live_feed_payload(with_start_times=False), START_TS) == START_TS


def test_live_game_returns_ingame_timeline_and_started_inning_markers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.timeline[0].ts >= INNING_1_START_TS
    assert [marker.label for marker in payload.period_markers] == ["1", "2"]
    assert payload.period_markers[0].start_ts == INNING_1_START_TS
    assert payload.period_markers[1].start_ts == INNING_2_START_TS
    assert payload.timeline[0].clock == "Top 1"
    assert any(point.clock == "Top 2" for point in payload.timeline)


def test_live_inning_2_omits_later_inning_markers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload(through_inning=2)),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert "3" not in [marker.label for marker in payload.period_markers]


def test_live_missing_start_times_falls_back_to_espn_wallclock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload(with_start_times=False)),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.resolve_espn_event_id",
        AsyncMock(return_value=ESPN_EVENT_ID),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_espn_mlb_summary",
        AsyncMock(return_value=espn_live_summary()),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert [marker.label for marker in payload.period_markers] == ["1", "2"]
    assert payload.period_markers[0].start_ts == int(
        datetime(2026, 8, 4, 19, 46, tzinfo=timezone.utc).timestamp()
    )


def test_live_missing_timestamps_returns_timeline_and_empty_markers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload(with_start_times=False)),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_espn_mlb_summary",
        AsyncMock(return_value=espn_live_summary(with_wallclock=False)),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.timeline
    assert payload.timeline[0].ts >= START_TS
    assert payload.period_markers == []


def test_scheduled_prediction_still_freezes_at_kickoff_and_has_empty_markers() -> None:
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason is None
    assert payload.period_markers == []
    assert payload.timeline[-1].ts <= START_TS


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

    monkeypatch.setattr("app.domains.mlb.kalshi_prediction.httpx.AsyncClient", _Client)
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail(status="final", status_label="Final")),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._utc_now",
        lambda: datetime(2026, 8, 4, 22, 30, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason is None
    assert payload.timeline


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

    monkeypatch.setattr("app.domains.mlb.kalshi_prediction.httpx.AsyncClient", _Client)
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail(status="final", status_label="Final")),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._utc_now",
        lambda: datetime(2026, 8, 4, 22, 30, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason is None
    assert payload.timeline


def test_halftime_uses_ingame_kalshi_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail(status="halftime", status_label="Middle 2nd")),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.timeline[0].ts >= INNING_1_START_TS
    assert [marker.label for marker in payload.period_markers] == ["1", "2"]


def test_live_request_does_not_join_inflight_pregame_refresh(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    started = asyncio.Event()
    release = asyncio.Event()
    status = {"value": "scheduled"}

    async def detail_for(_game_pk: str):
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
            "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
            detail_for,
        )
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
            AsyncMock(return_value=live_feed_payload()),
        )
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction.fetch_kalshi_candles",
            gated_candles,
        )
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction._utc_now",
            lambda: LIVE_NOW if status["value"] == "live" else FIXTURE_NOW,
        )
        scheduled_task = asyncio.create_task(get_kalshi_prediction(GAME_PK))
        await started.wait()
        status["value"] = "live"
        live_payload = await asyncio.wait_for(get_kalshi_prediction(GAME_PK), timeout=1)
        release.set()
        scheduled_payload = await scheduled_task
        return live_payload, scheduled_payload

    live_payload, scheduled_payload = asyncio.run(run_race())
    assert live_payload.unavailable_reason is None
    assert live_payload.timeline
    assert live_payload.timeline[0].ts >= INNING_1_START_TS
    assert live_payload.period_markers
    assert scheduled_payload.timeline[-1].ts <= START_TS


def test_late_pregame_refresh_does_not_replace_live_cache(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    started = asyncio.Event()
    release = asyncio.Event()
    status = {"value": "scheduled"}

    async def detail_for(_game_pk: str):
        if status["value"] == "live":
            return live_detail()
        return scheduled_detail()

    from app.domains.mlb.kalshi_prediction import _load_kalshi_prediction

    async def gated_load(detail):
        if detail.status == "scheduled" and not release.is_set():
            started.set()
            await release.wait()
        return await _load_kalshi_prediction(detail)

    async def run_race():
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
            detail_for,
        )
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
            AsyncMock(return_value=live_feed_payload()),
        )
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction._load_kalshi_prediction",
            gated_load,
        )
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction._utc_now",
            lambda: LIVE_NOW if status["value"] == "live" else FIXTURE_NOW,
        )
        scheduled_task = asyncio.create_task(get_kalshi_prediction(GAME_PK))
        await started.wait()
        status["value"] = "live"
        live_payload = await asyncio.wait_for(get_kalshi_prediction(GAME_PK), timeout=1)
        release.set()
        scheduled_payload = await scheduled_task
        _mock_prediction_io.fail_markets = True
        cached_live = await get_kalshi_prediction(GAME_PK)
        return live_payload, scheduled_payload, cached_live

    live_payload, scheduled_payload, cached_live = asyncio.run(run_race())
    assert live_payload.unavailable_reason is None
    assert live_payload.timeline
    assert live_payload.timeline[0].ts >= INNING_1_START_TS
    assert live_payload.period_markers
    assert scheduled_payload.timeline[-1].ts <= START_TS
    assert cached_live.unavailable_reason is None
    assert cached_live.timeline == live_payload.timeline
    assert cached_live.period_markers == live_payload.period_markers
    assert cached_live.timeline[0].ts >= INNING_1_START_TS


def test_scheduled_write_during_live_feed_fetch_is_not_served_as_live(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    scheduled_started = asyncio.Event()
    scheduled_release = asyncio.Event()
    feed_started = asyncio.Event()
    feed_release = asyncio.Event()
    status = {"value": "scheduled"}

    async def detail_for(_game_pk: str):
        if status["value"] == "live":
            return live_detail()
        return scheduled_detail()

    from app.domains.mlb.kalshi_prediction import _load_kalshi_prediction

    async def gated_load(detail):
        if detail.status == "scheduled" and not scheduled_release.is_set():
            scheduled_started.set()
            await scheduled_release.wait()
        return await _load_kalshi_prediction(detail)

    async def gated_feed(_game_pk: str) -> dict:
        feed_started.set()
        await feed_release.wait()
        return live_feed_payload()

    async def run_race():
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
            detail_for,
        )
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
            gated_feed,
        )
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction._load_kalshi_prediction",
            gated_load,
        )
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction._utc_now",
            lambda: LIVE_NOW if status["value"] == "live" else FIXTURE_NOW,
        )
        scheduled_task = asyncio.create_task(get_kalshi_prediction(GAME_PK))
        await scheduled_started.wait()
        status["value"] = "live"
        live_task = asyncio.create_task(get_kalshi_prediction(GAME_PK))
        await feed_started.wait()
        scheduled_release.set()
        scheduled_payload = await scheduled_task
        _mock_prediction_io.fail_markets = True
        feed_release.set()
        live_payload = await live_task
        _mock_prediction_io.fail_markets = False
        monkeypatch.setattr(
            "app.domains.mlb.kalshi_prediction._utc_now",
            lambda: LIVE_NOW + timedelta(seconds=16),
        )
        recovered_live = await get_kalshi_prediction(GAME_PK)
        return scheduled_payload, live_payload, recovered_live

    scheduled_payload, live_payload, recovered_live = asyncio.run(run_race())
    assert scheduled_payload.timeline
    assert scheduled_payload.timeline[-1].ts <= START_TS
    assert live_payload.unavailable_reason == "kalshi_error" or (
        live_payload.timeline and live_payload.timeline[0].ts >= INNING_1_START_TS
    )
    assert not (
        live_payload.unavailable_reason is None
        and live_payload.timeline
        and live_payload.timeline[-1].ts <= START_TS
    )
    assert recovered_live.unavailable_reason is None
    assert recovered_live.timeline
    assert recovered_live.timeline[0].ts >= INNING_1_START_TS
    assert recovered_live.period_markers


def test_live_success_is_cached_for_sixty_seconds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = {"value": LIVE_NOW}
    candle_calls = {"n": 0}

    async def counted_candles(*args, **kwargs):
        candle_calls["n"] += 1
        return await fetch_kalshi_candles(*args, **kwargs)

    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_kalshi_candles",
        counted_candles,
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: now["value"])
    first = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert first.unavailable_reason is None
    first_calls = candle_calls["n"]
    now["value"] = LIVE_NOW + timedelta(seconds=30)
    second = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert second.timeline == first.timeline
    assert candle_calls["n"] == first_calls
    now["value"] = LIVE_NOW + timedelta(seconds=61)
    third = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert third.unavailable_reason is None
    assert candle_calls["n"] > first_calls


def test_final_success_is_cached_for_fifteen_minutes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    final_now = datetime(2026, 8, 4, 22, 30, tzinfo=timezone.utc)
    now = {"value": final_now}
    candle_calls = {"n": 0}

    async def counted_candles(*args, **kwargs):
        candle_calls["n"] += 1
        return await fetch_kalshi_candles(*args, **kwargs)

    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_kalshi_candles",
        counted_candles,
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail(status="final", status_label="Final")),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: now["value"])
    first = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert first.unavailable_reason is None
    first_calls = candle_calls["n"]
    now["value"] = final_now + timedelta(minutes=14)
    second = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert second.timeline == first.timeline
    assert candle_calls["n"] == first_calls
    now["value"] = final_now + timedelta(minutes=16)
    third = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert third.unavailable_reason is None
    assert candle_calls["n"] > first_calls


def test_status_change_from_scheduled_to_live_evicts_pregame_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scheduled = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert scheduled.unavailable_reason is None
    assert scheduled.timeline[-1].ts <= START_TS
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    live = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert live.unavailable_reason is None
    assert live.timeline
    assert live.timeline[0].ts >= INNING_1_START_TS
    assert live.timeline != scheduled.timeline


def test_live_feed_failure_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(side_effect=RuntimeError("statsapi down")),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    with pytest.raises(RuntimeError, match="statsapi down"):
        asyncio.run(get_kalshi_prediction(GAME_PK))
    response = client.get(f"/api/mlb/games/{GAME_PK}/kalshi-prediction")
    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"


def test_live_kalshi_timeout_does_not_include_live_feed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def slow_feed(_game_pk: str) -> dict:
        await asyncio.sleep(0.35)
        return live_feed_payload()

    monkeypatch.setattr("app.domains.mlb.kalshi_prediction.KALSHI_TIMEOUT_SECONDS", 0.2)
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        slow_feed,
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.timeline[0].ts >= INNING_1_START_TS


def test_empty_payload_includes_period_markers(_mock_prediction_io: _KalshiHttp) -> None:
    _mock_prediction_io.markets = {"markets": []}
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason == "no_market"
    assert payload.period_markers == []


def test_no_open_market_returns_no_market(_mock_prediction_io: _KalshiHttp) -> None:
    _mock_prediction_io.markets = {"markets": []}
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason == "no_market"
    assert payload.timeline == []


def test_scheduled_prediction_returns_kalshi_timeline() -> None:
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.mlb_game_pk == GAME_PK
    assert payload.source_label == "Kalshi"
    assert payload.kickoff == START_ISO
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.away_win_pct == 41
    assert payload.home_win_pct == 60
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
            close = "0.41" if ticker == WSH_TICKER else "0.60"
            candles = [
                _candle(ts, close)
                for ts in range(max(start_ts, INNING_1_START_TS), end_ts + 1, 60)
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

    monkeypatch.setattr("app.domains.mlb.kalshi_prediction.httpx.AsyncClient", _Client)
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail(status="final", status_label="Final")),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._utc_now",
        lambda: datetime(2026, 8, 4, 22, 30, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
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


def test_live_inning_1_marker_survives_when_first_candle_is_next_minute(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    inning_1 = datetime(2026, 8, 4, 19, 45, 17, tzinfo=timezone.utc)
    first_candle = int(datetime(2026, 8, 4, 19, 46, tzinfo=timezone.utc).timestamp())
    original = _mock_prediction_io.handler

    def handler(request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if parsed.path.endswith("/markets/candlesticks"):
            start_ts = int(query["start_ts"])
            end_ts = int(query["end_ts"])
            markets = []
            for ticker, close in ((WSH_TICKER, "0.41"), (PHI_TICKER, "0.60")):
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

    feed = live_feed_payload()
    feed["liveData"]["plays"]["allPlays"][0]["about"]["startTime"] = inning_1.strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction.httpx.AsyncClient", _Client)
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=feed),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.timeline
    assert payload.timeline[0].ts == first_candle
    assert payload.period_markers
    assert payload.period_markers[0].label == "1"
    assert payload.period_markers[0].start_ts == int(inning_1.timestamp())


def test_final_delayed_first_pitch_matches_original_hhmm_ticker(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    closed = _markets_payload()
    delayed_start = "2026-08-04T20:10:00Z"
    seen_tickers: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if "/historical/" in parsed.path:
            return httpx.Response(200, json={"markets": []})
        if parsed.path.endswith("/markets"):
            event_ticker = query.get("event_ticker")
            if event_ticker:
                seen_tickers.append(event_ticker)
                if event_ticker == EVENT_TICKER:
                    return httpx.Response(200, json=closed)
                return httpx.Response(200, json={"markets": []})
            if query.get("status") == "open":
                return httpx.Response(200, json={"markets": []})
            return httpx.Response(200, json={"markets": []})
        return _mock_prediction_io.handler(request)

    transport = httpx.MockTransport(handler)

    class _Client(_REAL_ASYNC_CLIENT):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr("app.domains.mlb.kalshi_prediction.httpx.AsyncClient", _Client)
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(
            return_value=live_detail(
                status="final",
                status_label="Final",
                start_time=delayed_start,
            )
        ),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._utc_now",
        lambda: datetime(2026, 8, 4, 22, 30, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert EVENT_TICKER in seen_tickers
    delayed_hhmm = "KXMLBGAME-26AUG041610WSHPHI"
    assert delayed_hhmm in seen_tickers
    # Current-date exact HHMM is tried before the delayed original 15:40 ticker.
    assert seen_tickers.index(delayed_hhmm) < seen_tickers.index(EVENT_TICKER)
    # Nearby-day 16:10 tickers run only if the delayed same-date search misses.
    nearby_day = [
        ticker
        for ticker in seen_tickers
        if "1610WSHPHI" in ticker and "26AUG04" not in ticker
    ]
    assert nearby_day == []


def test_delayed_event_tickers_stay_small_enough_for_final_timeout() -> None:
    delayed = live_detail(
        status="final",
        status_label="Final",
        start_time="2026-08-04T20:10:00Z",
    )
    # Full delayed-final constructed path: current-date exact HHMM, then delayed
    # same-date HHMM. Nearby-day tickers run only if that search still misses.
    tickers = [
        *_same_day_event_tickers(delayed),
        *_delayed_event_tickers(delayed),
    ]
    # A 30-minute first-pitch delay still has to find the original 15:40 ticker.
    assert EVENT_TICKER in tickers
    # Each ticker is probed live then historical, one client per call.
    # Keep the full delayed-final list small enough to fit in the 30s timeout.
    probes = len(tickers) * 2
    assert probes * 0.25 < KALSHI_FINAL_TIMEOUT_SECONDS


def test_failed_refresh_returns_last_success(monkeypatch: pytest.MonkeyPatch) -> None:
    first = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert first.unavailable_reason is None
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._utc_now",
        lambda: FIXTURE_NOW + timedelta(seconds=61),
    )
    with patch(
        "app.domains.mlb.kalshi_prediction.fetch_kalshi_candles",
        new=AsyncMock(side_effect=TimeoutError("kalshi")),
    ):
        second = asyncio.run(get_kalshi_prediction(GAME_PK))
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
            "app.domains.mlb.kalshi_prediction.fetch_kalshi_candles",
            new=counted_fetch,
        ):
            await asyncio.gather(
                get_kalshi_prediction(GAME_PK),
                get_kalshi_prediction(GAME_PK),
            )

    asyncio.run(run_both())
    assert calls["n"] == 1


def test_kalshi_error_without_cache_returns_empty_payload(
    _mock_prediction_io: _KalshiHttp,
) -> None:
    _mock_prediction_io.fail_markets = True
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason == "kalshi_error"
    assert payload.timeline == []
    assert payload.as_of is None
    response = client.get(f"/api/mlb/games/{GAME_PK}/kalshi-prediction")
    assert response.status_code == 200
    assert response.json()["unavailable_reason"] == "kalshi_error"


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

    monkeypatch.setattr("app.domains.mlb.kalshi_prediction.httpx.AsyncClient", _Client)
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail(status="final", status_label="Final")),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._utc_now",
        lambda: datetime(2026, 8, 4, 22, 30, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason == "no_prices"
    assert payload.timeline == []


def test_failed_halftime_fetch_keeps_live_chart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    live = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert live.unavailable_reason is None
    assert live.timeline
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail(status="halftime", status_label="Middle 2nd")),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._utc_now",
        lambda: LIVE_NOW + timedelta(seconds=61),
    )
    with patch(
        "app.domains.mlb.kalshi_prediction.fetch_kalshi_candles",
        new=AsyncMock(side_effect=TimeoutError("kalshi")),
    ):
        halftime = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert halftime.unavailable_reason is None
    assert halftime.timeline == live.timeline
    assert halftime.as_of == live.as_of


def test_final_candle_fetch_caps_at_thirty_six_hours(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    final_now = datetime(2026, 8, 6, 16, 0, tzinfo=timezone.utc)
    cap_ts = INNING_1_START_TS + 36 * 60 * 60
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=live_detail(status="final", status_label="Final")),
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.fetch_mlb_live_feed",
        AsyncMock(return_value=live_feed_payload()),
    )
    monkeypatch.setattr("app.domains.mlb.kalshi_prediction._utc_now", lambda: final_now)
    payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert _mock_prediction_io.candle_requests
    max_end = max(int(request["end_ts"]) for request in _mock_prediction_io.candle_requests)
    assert max_end <= cap_ts
    assert max_end > INNING_1_START_TS + 12 * 60 * 60
    assert max_end < int(final_now.timestamp())


def test_failure_is_remembered_from_when_a_slow_attempt_ended(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = {"now": FIXTURE_NOW, "tries": 0}
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._utc_now", lambda: clock["now"]
    )

    async def times_out(_detail):
        clock["tries"] += 1
        clock["now"] += timedelta(seconds=20)
        raise TimeoutError("kalshi")

    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._load_kalshi_prediction", times_out
    )
    first = asyncio.run(get_kalshi_prediction(GAME_PK))
    clock["now"] += timedelta(seconds=14)
    second = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert first.unavailable_reason == second.unavailable_reason == "kalshi_error"
    assert clock["tries"] == 1
    clock["now"] += timedelta(seconds=2)
    asyncio.run(get_kalshi_prediction(GAME_PK))
    assert clock["tries"] == 2


def test_slow_final_failure_is_remembered(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = {"now": LIVE_NOW, "tries": 0}
    final = scheduled_detail().model_copy(update={"status": "final"})
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._utc_now", lambda: clock["now"]
    )
    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        AsyncMock(return_value=final),
    )

    async def times_out(_detail, **_kwargs):
        clock["tries"] += 1
        clock["now"] += timedelta(seconds=30)
        raise TimeoutError("kalshi")

    monkeypatch.setattr(
        "app.domains.mlb.kalshi_prediction._load_live_kalshi_prediction", times_out
    )
    asyncio.run(get_kalshi_prediction(GAME_PK))
    asyncio.run(get_kalshi_prediction(GAME_PK))
    assert clock["tries"] == 1
