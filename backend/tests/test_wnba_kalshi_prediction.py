import asyncio
import json
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from app.domains.wnba.game_detail import clear_game_detail_cache, normalize_espn_summary
from app.domains.wnba.kalshi_prediction import (
    canonical_wnba_abbrev,
    clear_kalshi_prediction_cache,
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
        self.candle_requests: list[dict[str, str]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if parsed.path.endswith("/markets/candlesticks"):
            self.candle_requests.append(query)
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
        if parsed.path.endswith("/markets"):
            if self.fail_markets:
                return httpx.Response(500, json={"error": "kalshi down"})
            assert query.get("series_ticker") == "KXWNBAGAME"
            return httpx.Response(200, json=self.markets)
        return httpx.Response(404, json={"error": "not found"})


@pytest.fixture(autouse=True)
def _mock_prediction_io(monkeypatch: pytest.MonkeyPatch) -> _KalshiHttp:
    kalshi = _KalshiHttp()
    transport = httpx.MockTransport(kalshi.handler)

    class _Client(httpx.AsyncClient):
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


def test_live_game_returns_not_pregame() -> None:
    with patch(
        "app.domains.wnba.kalshi_prediction.get_game_detail",
        new=AsyncMock(return_value=scheduled_detail(status="live")),
    ):
        payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason == "not_pregame"
    assert payload.timeline == []
    assert payload.as_of is None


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
