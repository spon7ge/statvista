import asyncio
import gzip
import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

_REAL_ASYNC_CLIENT = httpx.AsyncClient

from app.domains.nfl.game_detail import clear_game_detail_cache, normalize_espn_summary
from app.domains.nfl.kalshi_prediction import (
    append_flat_endpoint,
    candle_price,
    canonical_nfl_abbrev,
    clear_kalshi_prediction_cache,
    downsample_timeline,
    espn_game_start_ts,
    espn_period_markers,
    fetch_kalshi_candles,
    football_period_label,
    get_kalshi_prediction,
    kalshi_event_parts,
    match_kalshi_event,
    merge_team_series,
    team_market_ticker,
)
from app.main import app

ESPN_NFL_ABBREVS = (
    "ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE",
    "DAL", "DEN", "DET", "GB", "HOU", "IND", "JAX", "KC",
    "LAC", "LAR", "LV", "MIA", "MIN", "NE", "NO", "NYG",
    "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WSH",
)

FIXTURES = Path(__file__).parent / "fixtures"
HOU_TICKER = "KXNFLGAME-26DEC24HOUPHI-HOU"
PHI_TICKER = "KXNFLGAME-26DEC24HOUPHI-PHI"


def test_candle_price_prefers_close_then_previous_then_tight_midpoint() -> None:
    assert candle_price({"price": {"close_dollars": "0.76", "previous_dollars": "0.70"}}) == 0.76
    assert candle_price({"price": {"close_dollars": None, "previous_dollars": "0.70"}}) == 0.70
    assert candle_price({
        "price": {"close_dollars": None, "previous_dollars": None},
        "yes_bid": {"close_dollars": "0.48"},
        "yes_ask": {"close_dollars": "0.52"},
    }) == 0.50


def test_candle_price_allows_ten_cent_spread() -> None:
    assert candle_price({
        "price": {},
        "yes_bid": {"close_dollars": "0.45"},
        "yes_ask": {"close_dollars": "0.55"},
    }) == 0.50


def test_candle_price_rejects_wide_or_empty_book() -> None:
    assert candle_price({
        "price": {"close_dollars": None, "previous_dollars": None},
        "yes_bid": {"close_dollars": "0.00"},
        "yes_ask": {"close_dollars": "1.00"},
    }) is None


def test_candle_price_reads_historical_close_fields() -> None:
    assert candle_price({"price": {"close": "0.38", "previous": "0.37"}}) == 0.38
    assert candle_price({
        "price": {"close": None, "previous": None},
        "yes_bid": {"close": "0.48"},
        "yes_ask": {"close": "0.52"},
    }) == 0.50


def test_merge_carries_the_missing_side_forward() -> None:
    merged = merge_team_series([(100, 0.74)], [(100, 0.26), (160, 0.25)])
    assert merged == [(100, 0.74, 0.26), (160, 0.74, 0.25)]


def test_downsample_uses_time_buckets_and_keeps_extrema() -> None:
    points = [
        {"ts": i * 60, "away_win_pct": 50 + (i % 7), "home_win_pct": 50 - (i % 7)}
        for i in range(2500)
    ]
    sampled = downsample_timeline(points, limit=1000)
    assert len(sampled) <= 1000
    assert sampled[0]["ts"] == points[0]["ts"]
    assert sampled[-1]["ts"] == points[-1]["ts"]
    away_values = [point["away_win_pct"] for point in sampled]
    assert max(point["away_win_pct"] for point in points) in away_values
    assert min(point["away_win_pct"] for point in points) in away_values


def test_downsample_returns_short_or_empty_series_unchanged() -> None:
    assert downsample_timeline([]) == []
    points = [
        {"ts": 120, "away_win_pct": 60.0, "home_win_pct": 40.0},
        {"ts": 60, "away_win_pct": 55.0, "home_win_pct": 45.0},
    ]
    sampled = downsample_timeline(points, limit=1000)
    assert sampled == [
        {"ts": 60, "away_win_pct": 55.0, "home_win_pct": 45.0},
        {"ts": 120, "away_win_pct": 60.0, "home_win_pct": 40.0},
    ]


def test_flat_endpoint_does_not_change_as_of() -> None:
    points = [{"ts": 100, "away_win_pct": 75.0, "home_win_pct": 25.0}]
    extended = append_flat_endpoint(points, end_ts=400)
    assert extended[-1] == {"ts": 400, "away_win_pct": 75.0, "home_win_pct": 25.0}


def test_flat_endpoint_leaves_points_when_end_ts_is_not_later() -> None:
    points = [{"ts": 400, "away_win_pct": 75.0, "home_win_pct": 25.0}]
    assert append_flat_endpoint(points, end_ts=400) == points
    assert append_flat_endpoint(points, end_ts=100) == points
    assert append_flat_endpoint([], end_ts=400) == []


def test_houphi_candlestick_fixture_has_gapped_team_series() -> None:
    with gzip.open(FIXTURES / "kalshi_nfl_houphi_candlesticks.json.gz", "rt") as handle:
        payload = json.load(handle)

    series: dict[str, list[int]] = {HOU_TICKER: [], PHI_TICKER: []}
    for page in payload["pages"]:
        for market in page["body"]["markets"]:
            ticker = market["market_ticker"]
            if ticker in series:
                series[ticker].extend(
                    candle["end_period_ts"] for candle in market["candlesticks"]
                )

    assert series[HOU_TICKER]
    assert series[PHI_TICKER]
    for timestamps in series.values():
        ordered = sorted(timestamps)
        assert any(
            later - earlier > 60 for earlier, later in zip(ordered, ordered[1:])
        )


def test_houphi_fixture_maps_to_kalshi_event() -> None:
    markets = json.loads((FIXTURES / "kalshi_nfl_houphi_markets.json").read_text())["markets"]
    matched = match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=datetime(2026, 12, 25, 1, 15, tzinfo=timezone.utc),
        events=[{"event_ticker": markets[0]["event_ticker"], "markets": markets}],
    )
    assert matched["event_ticker"] == "KXNFLGAME-26DEC24HOUPHI"
    assert team_market_ticker(matched["event_ticker"], "HOU") == "KXNFLGAME-26DEC24HOUPHI-HOU"


def test_aliases_cover_jac_was_lar_and_all_32_teams() -> None:
    assert canonical_nfl_abbrev("JAC") == "JAX"
    assert canonical_nfl_abbrev("WAS") == "WSH"
    assert canonical_nfl_abbrev("LAR") == "LAR"
    assert canonical_nfl_abbrev("LA") == "LAR"


@pytest.mark.parametrize("abbrev", ESPN_NFL_ABBREVS)
def test_aliases_cover_espn_abbreviation(abbrev: str) -> None:
    assert canonical_nfl_abbrev(abbrev) == abbrev


def test_postponed_game_matches_within_three_days() -> None:
    matched = match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=datetime(2026, 12, 26, 1, 15, tzinfo=timezone.utc),
        events=[{"event_ticker": "KXNFLGAME-26DEC24HOUPHI", "markets": []}],
    )
    assert matched["event_ticker"] == "KXNFLGAME-26DEC24HOUPHI"


def test_kalshi_event_parts_returns_new_york_date_and_canonical_sides() -> None:
    assert kalshi_event_parts("KXNFLGAME-26DEC24HOUPHI") == (date(2026, 12, 24), "HOU", "PHI")
    assert kalshi_event_parts("KXNFLGAME-26DEC24JACWAS") == (date(2026, 12, 24), "JAX", "WSH")
    assert kalshi_event_parts("not-a-ticker") is None


def test_team_market_ticker_emits_kalshi_jac_was_and_lar() -> None:
    event = "KXNFLGAME-26DEC24HOUPHI"
    assert team_market_ticker(event, "JAX") == f"{event}-JAC"
    assert team_market_ticker(event, "JAC") == f"{event}-JAC"
    assert team_market_ticker(event, "WSH") == f"{event}-WAS"
    assert team_market_ticker(event, "WAS") == f"{event}-WAS"
    assert team_market_ticker(event, "LAR") == f"{event}-LAR"
    assert team_market_ticker(event, "HOU") == f"{event}-HOU"


def test_match_prefers_exact_new_york_date_over_nearby_event() -> None:
    matched = match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=datetime(2026, 12, 25, 1, 15, tzinfo=timezone.utc),
        events=[
            {"event_ticker": "KXNFLGAME-26DEC23HOUPHI", "markets": []},
            {"event_ticker": "KXNFLGAME-26DEC24HOUPHI", "markets": []},
        ],
    )
    assert matched["event_ticker"] == "KXNFLGAME-26DEC24HOUPHI"


def test_match_picks_closest_scheduled_time_when_multiple_events_remain() -> None:
    matched = match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=datetime(2026, 12, 25, 1, 15, tzinfo=timezone.utc),
        events=[
            {
                "event_ticker": "KXNFLGAME-26DEC23HOUPHI",
                "markets": [{"occurrence_datetime": "2026-12-23T18:00:00Z"}],
            },
            {
                "event_ticker": "KXNFLGAME-26DEC25HOUPHI",
                "markets": [{"occurrence_datetime": "2026-12-25T01:20:00Z"}],
            },
        ],
    )
    assert matched["event_ticker"] == "KXNFLGAME-26DEC25HOUPHI"


def test_match_maps_kalshi_jac_was_tickers_onto_espn_jax_wsh() -> None:
    matched = match_kalshi_event(
        away="JAX",
        home="WSH",
        kickoff=datetime(2026, 12, 25, 1, 15, tzinfo=timezone.utc),
        events=[{"event_ticker": "KXNFLGAME-26DEC24JACWAS", "markets": []}],
    )
    assert matched["event_ticker"] == "KXNFLGAME-26DEC24JACWAS"


def test_match_returns_none_when_teams_or_date_do_not_fit() -> None:
    kickoff = datetime(2026, 12, 25, 1, 15, tzinfo=timezone.utc)
    assert match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=kickoff,
        events=[{"event_ticker": "KXNFLGAME-26DEC24DALPHI", "markets": []}],
    ) is None
    assert match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=kickoff,
        events=[{"event_ticker": "KXNFLGAME-26DEC20HOUPHI", "markets": []}],
    ) is None


client = TestClient(app)
EVENT_ID = "401873140"
KICKOFF_ISO = "2026-12-25T01:15Z"
KICKOFF_TS = int(datetime(2026, 12, 25, 1, 15, tzinfo=timezone.utc).timestamp())
FIXTURE_NOW = datetime(2026, 12, 23, 8, 16, 54, tzinfo=timezone.utc)
FIXTURE_NOW_TS = int(FIXTURE_NOW.timestamp())
THREE_DAYS = 3 * 24 * 60 * 60


def setup_function() -> None:
    clear_game_detail_cache()
    clear_kalshi_prediction_cache()


def _scheduled_payload() -> dict:
    return json.loads((FIXTURES / "espn_nfl_summary_scheduled.json").read_text())


def scheduled_detail():
    return normalize_espn_summary(
        _scheduled_payload(),
        espn_event_id=EVENT_ID,
        fetched_at="2026-12-22T13:00:00-08:00",
    )


def live_detail():
    return scheduled_detail().model_copy(update={"status": "live"})


LIVE_NOW = datetime(2026, 12, 25, 2, 5, tzinfo=timezone.utc)
Q1_START = "2026-12-25T01:20:00Z"
Q2_START = "2026-12-25T01:50:00Z"
Q1_START_TS = int(datetime(2026, 12, 25, 1, 20, tzinfo=timezone.utc).timestamp())
Q2_START_TS = int(datetime(2026, 12, 25, 1, 50, tzinfo=timezone.utc).timestamp())


def live_summary_payload(*, period: int = 2) -> dict:
    payload = _scheduled_payload()
    competition = payload["header"]["competitions"][0]
    competition["status"] = {
        "period": period,
        "displayClock": "6:12",
        "type": {
            "state": "in",
            "completed": False,
            "name": "STATUS_IN_PROGRESS",
            "shortDetail": f"Q{period} 6:12",
            "detail": f"Q{period} 6:12",
        },
    }
    payload.pop("plays", None)
    payload["drives"] = {
        "previous": [
            {
                "id": "1",
                "plays": [
                    {
                        "id": "1",
                        "period": {"number": 1},
                        "clock": {"displayValue": "11:40"},
                        "wallclock": Q1_START,
                        "text": "kickoff",
                    },
                ],
            }
        ],
        "current": {
            "id": "2",
            "plays": [
                {
                    "id": "2",
                    "period": {"number": 2},
                    "clock": {"displayValue": "11:50"},
                    "wallclock": Q2_START,
                    "text": "q2",
                },
            ],
        },
    }
    return payload


def _drive_plays(payload: dict) -> list[dict]:
    drives = payload.get("drives") or {}
    plays: list[dict] = []
    for drive in drives.get("previous") or []:
        plays.extend(play for play in (drive.get("plays") or []) if isinstance(play, dict))
    current = drives.get("current")
    if isinstance(current, dict):
        plays.extend(play for play in (current.get("plays") or []) if isinstance(play, dict))
    return plays


def seed_ingame_candles(kalshi, *, start_ts: int, end_ts: int) -> None:
    prices = {HOU_TICKER: "0.61", PHI_TICKER: "0.39"}
    page = kalshi.pages[0]
    for market in page["body"]["markets"]:
        ticker = market["market_ticker"]
        if ticker not in prices:
            continue
        ts = start_ts
        while ts <= end_ts:
            market["candlesticks"].append(
                {
                    "end_period_ts": ts,
                    "price": {"close_dollars": prices[ticker], "previous_dollars": prices[ticker]},
                    "yes_bid": {"close_dollars": "0.60"},
                    "yes_ask": {"close_dollars": "0.62"},
                }
            )
            ts += 60


def _candlestick_fixture() -> dict:
    with gzip.open(FIXTURES / "kalshi_nfl_houphi_candlesticks.json.gz", "rt") as handle:
        return json.load(handle)


def candle_fixture() -> dict[str, list[dict]]:
    by_ticker: dict[str, dict[int, dict]] = {HOU_TICKER: {}, PHI_TICKER: {}}
    for page in _candlestick_fixture()["pages"]:
        for market in page["body"]["markets"]:
            ticker = market["market_ticker"]
            if ticker not in by_ticker:
                continue
            for candle in market["candlesticks"]:
                by_ticker[ticker][int(candle["end_period_ts"])] = candle
    return {
        ticker: [candles[ts] for ts in sorted(candles)]
        for ticker, candles in by_ticker.items()
    }


def _markets_fixture() -> dict:
    return json.loads((FIXTURES / "kalshi_nfl_houphi_markets.json").read_text())


def _latest_usable_ts(candles_by_ticker: dict[str, list[dict]], *, end_ts: int) -> int:
    latest = 0
    for candles in candles_by_ticker.values():
        for candle in candles:
            ts = int(candle["end_period_ts"])
            if ts <= end_ts and candle_price(candle) is not None:
                latest = max(latest, ts)
    return latest


class _KalshiHttp:
    def __init__(self) -> None:
        self.markets = _markets_fixture()
        self.pages = _candlestick_fixture()["pages"]
        self.candle_requests: list[dict[str, str]] = []
        self.fail_markets = False
        self.fail_candles = False
        self.fail_candle_windows: set[tuple[int, int]] = set()
        self.empty_prices = False
        self.empty_candles = False

    def handler(self, request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if parsed.path.endswith("/markets/candlesticks"):
            start_ts = int(query["start_ts"])
            end_ts = int(query["end_ts"])
            self.candle_requests.append(query)
            if self.fail_candles or (start_ts, end_ts) in self.fail_candle_windows:
                return httpx.Response(500, json={"error": "kalshi down"})
            return httpx.Response(200, json=self._candles_body(query, start_ts, end_ts))
        if "/historical/" in parsed.path:
            return httpx.Response(404, json={"error": "not found"})
        if parsed.path.endswith("/markets"):
            if self.fail_markets:
                return httpx.Response(500, json={"error": "kalshi down"})
            return httpx.Response(200, json=self.markets)
        return httpx.Response(404, json={"error": "not found"})

    def _candles_body(self, query: dict[str, str], start_ts: int, end_ts: int) -> dict:
        wanted = [ticker for ticker in query.get("market_tickers", "").split(",") if ticker]
        markets = []
        for ticker in wanted:
            candles: dict[int, dict] = {}
            for page in self.pages:
                for market in page["body"]["markets"]:
                    if market["market_ticker"] != ticker:
                        continue
                    for candle in market["candlesticks"]:
                        ts = int(candle["end_period_ts"])
                        if start_ts <= ts <= end_ts:
                            candles[ts] = candle
            rows = [candles[ts] for ts in sorted(candles)]
            if self.empty_candles:
                rows = []
            elif self.empty_prices:
                rows = [
                    {
                        **candle,
                        "price": {"close_dollars": None, "previous_dollars": None},
                        "yes_bid": {"close_dollars": "0.00"},
                        "yes_ask": {"close_dollars": "1.00"},
                    }
                    for candle in rows
                ]
            markets.append({"market_ticker": ticker, "candlesticks": rows})
        return {"markets": markets}


@pytest.fixture(autouse=True)
def _mock_prediction_io(monkeypatch: pytest.MonkeyPatch) -> _KalshiHttp:
    kalshi = _KalshiHttp()
    transport = httpx.MockTransport(kalshi.handler)

    class _Client(_REAL_ASYNC_CLIENT):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.httpx.AsyncClient",
        _Client,
    )
    monkeypatch.setattr(
        "app.domains.nfl.game_detail.fetch_espn_summary",
        AsyncMock(return_value=_scheduled_payload()),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=_scheduled_payload()),
    )
    monkeypatch.setattr(
        "app.domains.nfl.game_detail.fetch_espn_depth_chart",
        AsyncMock(return_value={}),
    )
    monkeypatch.setattr(
        "app.providers.espn.nfl_roster.fetch_espn_roster",
        AsyncMock(return_value={}),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction._utc_now",
        lambda: FIXTURE_NOW,
    )
    return kalshi


def test_scheduled_detail_exposes_espn_iso_kickoff() -> None:
    detail = scheduled_detail()
    assert detail.game_date == "2026-12-25"
    assert detail.kickoff == KICKOFF_ISO


def test_kalshi_prediction_route_404_for_invalid_id() -> None:
    response = client.get("/api/nfl/games/bad-id/kalshi-prediction")
    assert response.status_code == 404
    assert response.json()["detail"] == "Game not found"
    assert response.headers["cache-control"] == "no-store"


def test_kalshi_prediction_route_502_when_espn_fails() -> None:
    with patch(
        "app.domains.nfl.routes.get_kalshi_prediction",
        new=AsyncMock(side_effect=RuntimeError("espn down")),
    ):
        response = client.get("/api/nfl/games/401873140/kalshi-prediction")
    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"


def test_live_game_returns_ingame_timeline_and_started_period_markers(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    seed_ingame_candles(_mock_prediction_io, start_ts=Q1_START_TS, end_ts=int(LIVE_NOW.timestamp()))
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.timeline[0].ts >= Q1_START_TS
    assert [marker.label for marker in payload.period_markers] == ["Q1", "Q2"]
    assert payload.period_markers[0].start_ts == Q1_START_TS
    assert payload.period_markers[1].start_ts == Q2_START_TS
    assert payload.timeline[0].clock == "Q1 11:40"
    assert any(point.clock == "Q2 11:50" for point in payload.timeline)


def test_live_q2_omits_later_period_markers(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    seed_ingame_candles(_mock_prediction_io, start_ts=Q1_START_TS, end_ts=int(LIVE_NOW.timestamp()))
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.get_game_detail", AsyncMock(return_value=live_detail()))
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert "Q3" not in [marker.label for marker in payload.period_markers]
    assert "Q4" not in [marker.label for marker in payload.period_markers]


def test_live_missing_wallclock_returns_timeline_and_empty_markers(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    seed_ingame_candles(_mock_prediction_io, start_ts=KICKOFF_TS, end_ts=int(LIVE_NOW.timestamp()))
    summary = live_summary_payload()
    for play in _drive_plays(summary):
        play.pop("wallclock", None)
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.get_game_detail", AsyncMock(return_value=live_detail()))
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.fetch_espn_summary", AsyncMock(return_value=summary))
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.timeline
    assert payload.timeline[0].ts >= KICKOFF_TS
    assert payload.period_markers == []


def test_scheduled_prediction_still_freezes_at_kickoff_and_has_empty_markers() -> None:
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.period_markers == []
    assert payload.timeline[-1].ts <= KICKOFF_TS


def test_final_game_matches_closed_markets(monkeypatch: pytest.MonkeyPatch, _mock_prediction_io) -> None:
    closed = _markets_fixture()

    def handler(request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if "/historical/" in parsed.path:
            return httpx.Response(200, json={"markets": []})
        if parsed.path.endswith("/markets"):
            if query.get("event_ticker") == "KXNFLGAME-26DEC24HOUPHI":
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

    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.httpx.AsyncClient", _Client)
    seed_ingame_candles(
        _mock_prediction_io,
        start_ts=Q1_START_TS,
        end_ts=int(datetime(2026, 12, 25, 4, 10, tzinfo=timezone.utc).timestamp()),
    )
    final = live_detail().model_copy(update={"status": "final"})
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.get_game_detail", AsyncMock(return_value=final))
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction._utc_now",
        lambda: datetime(2026, 12, 25, 4, 10, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline


def test_live_request_does_not_join_inflight_pregame_refresh(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    seed_ingame_candles(_mock_prediction_io, start_ts=Q1_START_TS, end_ts=int(LIVE_NOW.timestamp()))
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
            "app.domains.nfl.kalshi_prediction.get_game_detail",
            detail_for,
        )
        monkeypatch.setattr(
            "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
            AsyncMock(return_value=live_summary_payload(period=2)),
        )
        monkeypatch.setattr(
            "app.domains.nfl.kalshi_prediction.fetch_kalshi_candles",
            gated_candles,
        )
        monkeypatch.setattr(
            "app.domains.nfl.kalshi_prediction._utc_now",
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


def test_late_pregame_refresh_does_not_replace_live_cache(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    seed_ingame_candles(
        _mock_prediction_io,
        start_ts=KICKOFF_TS - 15 * 60,
        end_ts=int(LIVE_NOW.timestamp()),
    )
    started = asyncio.Event()
    release = asyncio.Event()
    status = {"value": "scheduled"}

    async def detail_for(_espn_event_id: str):
        if status["value"] == "live":
            return live_detail()
        return scheduled_detail()

    from app.domains.nfl.kalshi_prediction import _load_kalshi_prediction

    async def gated_load(detail):
        if detail.status == "scheduled" and not release.is_set():
            started.set()
            await release.wait()
        return await _load_kalshi_prediction(detail)

    async def run_race():
        monkeypatch.setattr(
            "app.domains.nfl.kalshi_prediction.get_game_detail",
            detail_for,
        )
        monkeypatch.setattr(
            "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
            AsyncMock(return_value=live_summary_payload(period=2)),
        )
        monkeypatch.setattr(
            "app.domains.nfl.kalshi_prediction._load_kalshi_prediction",
            gated_load,
        )
        monkeypatch.setattr(
            "app.domains.nfl.kalshi_prediction._utc_now",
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
    seed_ingame_candles(
        _mock_prediction_io,
        start_ts=KICKOFF_TS - 15 * 60,
        end_ts=int(LIVE_NOW.timestamp()),
    )
    scheduled_started = asyncio.Event()
    scheduled_release = asyncio.Event()
    espn_started = asyncio.Event()
    espn_release = asyncio.Event()
    status = {"value": "scheduled"}

    async def detail_for(_espn_event_id: str):
        if status["value"] == "live":
            return live_detail()
        return scheduled_detail()

    from app.domains.nfl.kalshi_prediction import _load_kalshi_prediction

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
            "app.domains.nfl.kalshi_prediction.get_game_detail",
            detail_for,
        )
        monkeypatch.setattr(
            "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
            gated_summary,
        )
        monkeypatch.setattr(
            "app.domains.nfl.kalshi_prediction._load_kalshi_prediction",
            gated_load,
        )
        monkeypatch.setattr(
            "app.domains.nfl.kalshi_prediction._utc_now",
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
            "app.domains.nfl.kalshi_prediction._utc_now",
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


def test_halftime_uses_ingame_kalshi_path(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    seed_ingame_candles(_mock_prediction_io, start_ts=Q1_START_TS, end_ts=int(LIVE_NOW.timestamp()))
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail().model_copy(update={"status": "halftime"})),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.timeline[0].ts >= Q1_START_TS
    assert [marker.label for marker in payload.period_markers] == ["Q1", "Q2"]


def test_live_success_is_cached_for_sixty_seconds(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    seed_ingame_candles(_mock_prediction_io, start_ts=Q1_START_TS, end_ts=int(LIVE_NOW.timestamp()) + 120)
    now = {"value": LIVE_NOW}
    candle_calls = {"n": 0}

    async def counted_candles(*args, **kwargs):
        candle_calls["n"] += 1
        return await fetch_kalshi_candles(*args, **kwargs)

    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_kalshi_candles",
        counted_candles,
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: now["value"])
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
    _mock_prediction_io: _KalshiHttp,
) -> None:
    scheduled = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert scheduled.unavailable_reason is None
    assert scheduled.timeline[-1].ts <= KICKOFF_TS
    seed_ingame_candles(_mock_prediction_io, start_ts=Q1_START_TS, end_ts=int(LIVE_NOW.timestamp()))
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    live = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert live.unavailable_reason is None
    assert live.timeline
    assert live.timeline[0].ts >= Q1_START_TS
    assert live.timeline != scheduled.timeline


def test_final_game_falls_back_to_settled_markets(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    settled = _markets_fixture()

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
            if query.get("event_ticker") == "KXNFLGAME-26DEC24HOUPHI":
                return httpx.Response(200, json=settled)
            return httpx.Response(200, json={"markets": []})
        return _mock_prediction_io.handler(request)

    transport = httpx.MockTransport(handler)

    class _Client(_REAL_ASYNC_CLIENT):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.httpx.AsyncClient", _Client)
    seed_ingame_candles(
        _mock_prediction_io,
        start_ts=Q1_START_TS,
        end_ts=int(datetime(2026, 12, 25, 4, 10, tzinfo=timezone.utc).timestamp()),
    )
    final = live_detail().model_copy(update={"status": "final"})
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.get_game_detail", AsyncMock(return_value=final))
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction._utc_now",
        lambda: datetime(2026, 12, 25, 4, 10, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline


def test_live_espn_summary_failure_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(side_effect=RuntimeError("espn down")),
    )
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    with pytest.raises(RuntimeError, match="espn down"):
        asyncio.run(get_kalshi_prediction(EVENT_ID))
    response = client.get(f"/api/nfl/games/{EVENT_ID}/kalshi-prediction")
    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"


def test_live_kalshi_timeout_does_not_include_espn_summary(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    seed_ingame_candles(_mock_prediction_io, start_ts=Q1_START_TS, end_ts=int(LIVE_NOW.timestamp()))

    async def slow_summary(_espn_event_id: str) -> dict:
        await asyncio.sleep(0.35)
        return live_summary_payload(period=2)

    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.KALSHI_TIMEOUT_SECONDS", 0.2)
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        slow_summary,
    )
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.timeline[0].ts >= Q1_START_TS


def test_failed_refresh_returns_last_success() -> None:
    first = asyncio.run(get_kalshi_prediction("401873140"))
    assert first.unavailable_reason is None
    with patch(
        "app.domains.nfl.kalshi_prediction.fetch_kalshi_candles",
        new=AsyncMock(side_effect=TimeoutError("kalshi")),
    ):
        second = asyncio.run(get_kalshi_prediction("401873140"))
    assert second.timeline == first.timeline
    assert second.as_of == first.as_of


def test_simultaneous_requests_share_one_kalshi_fetch() -> None:
    calls = {"n": 0}

    async def counted_fetch(*args, **kwargs):
        calls["n"] += 1
        await asyncio.sleep(0.05)
        return candle_fixture()

    async def run_both():
        with patch(
            "app.domains.nfl.kalshi_prediction.fetch_kalshi_candles",
            new=counted_fetch,
        ):
            await asyncio.gather(
                get_kalshi_prediction("401873140"),
                get_kalshi_prediction("401873140"),
            )

    asyncio.run(run_both())
    assert calls["n"] == 1


def test_scheduled_prediction_returns_kalshi_timeline() -> None:
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    candles = candle_fixture()
    expected_as_of = datetime.fromtimestamp(
        _latest_usable_ts(candles, end_ts=FIXTURE_NOW_TS),
        tz=timezone.utc,
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    assert payload.espn_event_id == EVENT_ID
    assert payload.source_label == "Kalshi"
    assert payload.kickoff == KICKOFF_ISO
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.as_of == expected_as_of
    assert payload.timeline[-1].ts == FIXTURE_NOW_TS
    assert payload.away_win_pct == payload.timeline[-1].away_win_pct
    assert payload.home_win_pct == payload.timeline[-1].home_win_pct
    last_away = None
    last_home = None
    for candle in candles[HOU_TICKER]:
        if int(candle["end_period_ts"]) <= FIXTURE_NOW_TS:
            price = candle_price(candle)
            if price is not None:
                last_away = round(price * 100, 4)
    for candle in candles[PHI_TICKER]:
        if int(candle["end_period_ts"]) <= FIXTURE_NOW_TS:
            price = candle_price(candle)
            if price is not None:
                last_home = round(price * 100, 4)
    assert payload.away_win_pct == last_away
    assert payload.home_win_pct == last_home
    assert payload.as_of != datetime.fromtimestamp(
        payload.timeline[-1].ts, tz=timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_kalshi_prediction_route_200_sets_no_store() -> None:
    response = client.get(f"/api/nfl/games/{EVENT_ID}/kalshi-prediction")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["source_label"] == "Kalshi"
    assert body["unavailable_reason"] is None
    assert body["timeline"]


def test_no_market_returns_empty_scheduled_payload(_mock_prediction_io: _KalshiHttp) -> None:
    _mock_prediction_io.markets = {"cursor": "", "markets": []}
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason == "no_market"
    assert payload.timeline == []
    assert payload.away_win_pct is None
    assert payload.home_win_pct is None
    assert payload.as_of is None
    response = client.get(f"/api/nfl/games/{EVENT_ID}/kalshi-prediction")
    assert response.status_code == 200
    assert response.json()["unavailable_reason"] == "no_market"


def test_no_prices_returns_empty_scheduled_payload(_mock_prediction_io: _KalshiHttp) -> None:
    _mock_prediction_io.empty_prices = True
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason == "no_prices"
    assert payload.timeline == []
    assert payload.as_of is None
    assert payload.away_win_pct is None
    assert payload.home_win_pct is None


def test_kalshi_error_without_cache_returns_empty_payload(
    _mock_prediction_io: _KalshiHttp,
) -> None:
    _mock_prediction_io.fail_markets = True
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason == "kalshi_error"
    assert payload.timeline == []
    assert payload.as_of is None
    response = client.get(f"/api/nfl/games/{EVENT_ID}/kalshi-prediction")
    assert response.status_code == 200
    assert response.json()["unavailable_reason"] == "kalshi_error"


def test_page_boundary_candle_is_kept_once() -> None:
    open_ts = int(datetime(2026, 12, 15, 5, 5, tzinfo=timezone.utc).timestamp())
    candles = asyncio.run(
        fetch_kalshi_candles(
            [HOU_TICKER, PHI_TICKER],
            start_ts=open_ts,
            end_ts=FIXTURE_NOW_TS,
        )
    )
    fixture_overlap = 1797829500
    raw_count = 0
    for page in _candlestick_fixture()["pages"]:
        for market in page["body"]["markets"]:
            raw_count += sum(
                1
                for candle in market["candlesticks"]
                if int(candle["end_period_ts"]) == fixture_overlap
            )
    assert raw_count > 2
    for ticker in (HOU_TICKER, PHI_TICKER):
        timestamps = [int(candle["end_period_ts"]) for candle in candles[ticker]]
        assert timestamps == sorted(set(timestamps))
        assert timestamps.count(fixture_overlap) == 1


def test_series_stops_at_kickoff_even_if_later_candles_exist(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    after_kickoff = datetime(2026, 12, 25, 2, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction._utc_now",
        lambda: after_kickoff,
    )
    extra_ts = KICKOFF_TS + 60
    for page in _mock_prediction_io.pages:
        for market in page["body"]["markets"]:
            market["candlesticks"].append(
                {
                    "end_period_ts": extra_ts,
                    "price": {"close_dollars": "0.99", "previous_dollars": "0.99"},
                    "yes_bid": {"close_dollars": "0.98"},
                    "yes_ask": {"close_dollars": "0.99"},
                }
            )
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.timeline[-1].ts == KICKOFF_TS
    assert all(point.ts <= KICKOFF_TS for point in payload.timeline)
    as_of_ts = int(datetime.fromisoformat(payload.as_of.replace("Z", "+00:00")).timestamp())
    assert as_of_ts <= KICKOFF_TS
    assert as_of_ts != extra_ts


def test_candles_page_in_three_day_windows(_mock_prediction_io: _KalshiHttp) -> None:
    asyncio.run(get_kalshi_prediction(EVENT_ID))
    windows = [
        (int(request["start_ts"]), int(request["end_ts"]))
        for request in _mock_prediction_io.candle_requests
    ]
    assert windows
    assert all(end - start <= THREE_DAYS for start, end in windows)
    starts = sorted({start for start, _ in windows})
    assert starts[0] == int(datetime(2026, 12, 15, 5, 5, tzinfo=timezone.utc).timestamp())
    for earlier, later in zip(starts, starts[1:]):
        assert later - earlier == THREE_DAYS
    assert max(end for _, end in windows) == FIXTURE_NOW_TS
    assert all(request["period_interval"] == "1" for request in _mock_prediction_io.candle_requests)
    tickers = _mock_prediction_io.candle_requests[0]["market_tickers"]
    assert HOU_TICKER in tickers
    assert PHI_TICKER in tickers


def test_failed_candle_page_does_not_return_partial_series(
    _mock_prediction_io: _KalshiHttp,
) -> None:
    first = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert first.unavailable_reason is None
    clear_kalshi_prediction_cache()
    windows_before = list(_mock_prediction_io.candle_requests)
    assert windows_before
    start_ts, end_ts = (
        int(windows_before[0]["start_ts"]),
        int(windows_before[0]["end_ts"]),
    )
    _mock_prediction_io.fail_candle_windows.add((start_ts, end_ts))
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason == "kalshi_error"
    assert payload.timeline == []


def test_refresh_reuses_candles_older_than_fifteen_minutes(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    asyncio.run(get_kalshi_prediction(EVENT_ID))
    first_start = min(int(request["start_ts"]) for request in _mock_prediction_io.candle_requests)
    later = FIXTURE_NOW + timedelta(seconds=61)
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: later)
    _mock_prediction_io.candle_requests.clear()
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    refresh_starts = [
        int(request["start_ts"]) for request in _mock_prediction_io.candle_requests
    ]
    assert refresh_starts
    assert min(refresh_starts) > first_start
    assert min(refresh_starts) >= int(later.timestamp()) - 15 * 60


def test_refresh_failure_after_success_ttl_returns_last_success(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    first = asyncio.run(get_kalshi_prediction(EVENT_ID))
    later = datetime(2026, 12, 23, 8, 18, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: later)
    _mock_prediction_io.fail_candles = True
    second = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert second.timeline == first.timeline
    assert second.as_of == first.as_of
    assert second.unavailable_reason is None


def test_unavailable_reasons_are_logged_separately(
    caplog: pytest.LogCaptureFixture,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    caplog.set_level(logging.INFO)
    with patch(
        "app.domains.nfl.kalshi_prediction.get_game_detail",
        new=AsyncMock(return_value=live_detail().model_copy(update={"status": "postponed"})),
    ):
        asyncio.run(get_kalshi_prediction(EVENT_ID))
    clear_kalshi_prediction_cache()
    _mock_prediction_io.markets = {"cursor": "", "markets": []}
    asyncio.run(get_kalshi_prediction(EVENT_ID))
    clear_kalshi_prediction_cache()
    _mock_prediction_io.markets = _markets_fixture()
    _mock_prediction_io.empty_prices = True
    asyncio.run(get_kalshi_prediction(EVENT_ID))
    clear_kalshi_prediction_cache()
    _mock_prediction_io.empty_prices = False
    _mock_prediction_io.fail_markets = True
    asyncio.run(get_kalshi_prediction(EVENT_ID))
    messages = " ".join(record.getMessage() for record in caplog.records)
    assert "not_pregame" in messages
    assert "no_market" in messages
    assert "no_prices" in messages
    assert "kalshi_error" in messages


def test_kickoff_timeout_keeps_frozen_scheduled_series(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    first = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert first.unavailable_reason is None
    assert first.timeline
    after_kickoff = datetime(2026, 12, 25, 2, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction._utc_now",
        lambda: after_kickoff,
    )
    _mock_prediction_io.fail_candles = True
    second = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert second.unavailable_reason is None
    assert second.timeline == first.timeline
    assert second.as_of == first.as_of


def test_refresh_no_market_keeps_last_success(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    first = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert first.unavailable_reason is None
    later = FIXTURE_NOW + timedelta(seconds=61)
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: later)
    _mock_prediction_io.markets = {"cursor": "", "markets": []}
    second = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert second.unavailable_reason is None
    assert second.timeline == first.timeline
    assert second.as_of == first.as_of


def test_refresh_no_prices_keeps_last_success(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    first = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert first.unavailable_reason is None
    later = FIXTURE_NOW + timedelta(seconds=61)
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: later)
    _mock_prediction_io.empty_prices = True
    second = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert second.unavailable_reason is None
    assert second.timeline == first.timeline
    assert second.as_of == first.as_of


def test_empty_candles_retry_refetches_from_market_open(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    open_ts = int(datetime(2026, 12, 15, 5, 5, tzinfo=timezone.utc).timestamp())
    _mock_prediction_io.empty_candles = True
    first = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert first.unavailable_reason == "no_prices"
    later = FIXTURE_NOW + timedelta(seconds=16)
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: later)
    _mock_prediction_io.empty_candles = False
    _mock_prediction_io.candle_requests.clear()
    second = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert second.unavailable_reason is None
    assert second.timeline
    retry_starts = [
        int(request["start_ts"]) for request in _mock_prediction_io.candle_requests
    ]
    assert retry_starts
    assert min(retry_starts) == open_ts


def test_football_period_label_uses_quarters_then_overtime() -> None:
    assert football_period_label(1) == "Q1"
    assert football_period_label(4) == "Q4"
    assert football_period_label(5) == "OT"
    assert football_period_label(6) == "OT2"


def test_espn_period_markers_use_first_wallclock_of_each_started_period() -> None:
    payload = {
        "plays": [
            {"period": {"number": 3}, "wallclock": "2026-12-25T02:20:00Z"},
        ],
        "drives": {
            "previous": [
                {
                    "id": "1",
                    "plays": [
                        {"period": {"number": 1}, "wallclock": "2026-12-25T01:20:00Z"},
                        {"period": {"number": 1}, "wallclock": "2026-12-25T01:21:00Z"},
                    ],
                }
            ],
            "current": {
                "id": "2",
                "plays": [
                    {"period": {"number": 2}, "wallclock": "2026-12-25T01:50:00Z"},
                ],
            },
        },
    }
    assert espn_period_markers(payload) == [
        {"label": "Q1", "start_ts": Q1_START_TS},
        {"label": "Q2", "start_ts": Q2_START_TS},
    ]


def test_espn_period_markers_empty_without_wallclock() -> None:
    payload = {
        "drives": {
            "previous": [],
            "current": {
                "id": "1",
                "plays": [{"period": {"number": 1}, "clock": {"displayValue": "11:40"}}],
            },
        }
    }
    assert espn_period_markers(payload) == []


def test_espn_game_start_falls_back_to_kickoff() -> None:
    assert espn_game_start_ts({"drives": {}}, KICKOFF_TS) == KICKOFF_TS
    assert espn_game_start_ts({"plays": [{"wallclock": Q1_START}]}, KICKOFF_TS) == KICKOFF_TS


def test_espn_game_start_uses_first_drive_play_wallclock() -> None:
    payload = {
        "plays": [{"wallclock": "2026-12-25T01:10:00Z"}],
        "drives": {
            "previous": [
                {"id": "1", "plays": [{"wallclock": Q1_START}]},
            ],
            "current": {
                "id": "2",
                "plays": [{"wallclock": Q2_START}],
            },
        },
    }
    assert espn_game_start_ts(payload, KICKOFF_TS) == Q1_START_TS


def test_empty_payload_includes_period_markers() -> None:
    from app.domains.nfl.kalshi_prediction import _empty_payload

    payload = _empty_payload(scheduled_detail(), reason="no_market")
    assert payload.period_markers == []


def test_final_game_uses_historical_markets_and_candles(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    historical = _markets_fixture()

    def handler(request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        query = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        if parsed.path.endswith("/historical/markets"):
            if query.get("event_ticker") == "KXNFLGAME-26DEC24HOUPHI":
                return httpx.Response(200, json=historical)
            return httpx.Response(200, json={"markets": []})
        if "/historical/markets/" in parsed.path and parsed.path.endswith("/candlesticks"):
            ticker = parsed.path.split("/historical/markets/")[-1].split("/")[0]
            start_ts = int(query["start_ts"])
            end_ts = int(query["end_ts"])
            body = _mock_prediction_io._candles_body(
                {"market_tickers": ticker},
                start_ts,
                end_ts,
            )
            candles = body["markets"][0]["candlesticks"] if body["markets"] else []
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

    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.httpx.AsyncClient", _Client)
    seed_ingame_candles(
        _mock_prediction_io,
        start_ts=Q1_START_TS,
        end_ts=int(datetime(2026, 12, 25, 4, 10, tzinfo=timezone.utc).timestamp()),
    )
    final = live_detail().model_copy(update={"status": "final"})
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.get_game_detail", AsyncMock(return_value=final))
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction._utc_now",
        lambda: datetime(2026, 12, 25, 4, 10, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    assert payload.timeline
    assert payload.period_markers


def test_live_q1_marker_survives_when_first_candle_is_next_minute(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    q1_start = datetime(2026, 12, 25, 1, 20, 17, tzinfo=timezone.utc)
    first_candle = int(datetime(2026, 12, 25, 1, 21, tzinfo=timezone.utc).timestamp())
    seed_ingame_candles(
        _mock_prediction_io,
        start_ts=first_candle,
        end_ts=int(LIVE_NOW.timestamp()),
    )
    summary = live_summary_payload(period=2)
    summary["drives"]["previous"][0]["plays"][0]["wallclock"] = q1_start.strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=summary),
    )
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.timeline
    assert payload.timeline[0].ts == first_candle
    assert payload.period_markers
    assert payload.period_markers[0].label == "Q1"
    assert payload.period_markers[0].start_ts == int(q1_start.timestamp())


def test_final_historical_candlestick_404_returns_no_prices(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    _mock_prediction_io.empty_candles = True
    final = live_detail().model_copy(update={"status": "final"})
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.get_game_detail", AsyncMock(return_value=final))
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction._utc_now",
        lambda: datetime(2026, 12, 25, 4, 10, tzinfo=timezone.utc),
    )
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason == "no_prices"
    assert payload.timeline == []


def test_failed_halftime_fetch_keeps_live_chart(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    seed_ingame_candles(_mock_prediction_io, start_ts=Q1_START_TS, end_ts=int(LIVE_NOW.timestamp()) + 120)
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail()),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=2)),
    )
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: LIVE_NOW)
    live = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert live.unavailable_reason is None
    assert live.timeline
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.get_game_detail",
        AsyncMock(return_value=live_detail().model_copy(update={"status": "halftime"})),
    )
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction._utc_now",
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
    final_now = datetime(2026, 12, 27, 16, 0, tzinfo=timezone.utc)
    cap_ts = Q1_START_TS + 36 * 60 * 60
    seed_ingame_candles(
        _mock_prediction_io,
        start_ts=Q1_START_TS,
        end_ts=cap_ts,
    )
    final = live_detail().model_copy(update={"status": "final"})
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction.get_game_detail", AsyncMock(return_value=final))
    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction.fetch_espn_summary",
        AsyncMock(return_value=live_summary_payload(period=4)),
    )
    monkeypatch.setattr("app.domains.nfl.kalshi_prediction._utc_now", lambda: final_now)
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
        "app.domains.nfl.kalshi_prediction._utc_now", lambda: clock["now"]
    )

    async def times_out(_detail):
        clock["tries"] += 1
        clock["now"] += timedelta(seconds=20)
        raise TimeoutError("kalshi")

    monkeypatch.setattr(
        "app.domains.nfl.kalshi_prediction._load_kalshi_prediction", times_out
    )
    first = asyncio.run(get_kalshi_prediction(EVENT_ID))
    clock["now"] += timedelta(seconds=14)
    second = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert first.unavailable_reason == second.unavailable_reason == "kalshi_error"
    assert clock["tries"] == 1
    clock["now"] += timedelta(seconds=2)
    asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert clock["tries"] == 2
