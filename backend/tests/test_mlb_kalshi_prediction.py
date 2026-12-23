import asyncio
import json
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from app.domains.mlb.game_detail import normalize_mlb_live_feed
from app.domains.mlb.kalshi_prediction import (
    canonical_mlb_kalshi_abbrev,
    clear_kalshi_prediction_cache,
    get_kalshi_prediction,
    kalshi_event_parts,
    match_kalshi_event,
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
        if parsed.path.endswith("/markets"):
            if self.fail_markets:
                return httpx.Response(500, json={"error": "kalshi down"})
            assert query.get("series_ticker") == "KXMLBGAME"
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


def test_live_game_returns_not_pregame() -> None:
    with patch(
        "app.domains.mlb.kalshi_prediction.get_mlb_game_detail",
        new=AsyncMock(return_value=scheduled_detail(status="live")),
    ):
        payload = asyncio.run(get_kalshi_prediction(GAME_PK))
    assert payload.unavailable_reason == "not_pregame"
    assert payload.timeline == []
    assert payload.as_of is None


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
