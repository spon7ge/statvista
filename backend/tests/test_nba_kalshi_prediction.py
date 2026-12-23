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

from app.domains.nba.game_detail import clear_game_detail_cache, normalize_espn_summary
from app.domains.nba.kalshi_prediction import (
    append_flat_endpoint,
    candle_price,
    canonical_nba_abbrev,
    clear_kalshi_prediction_cache,
    downsample_timeline,
    fetch_kalshi_candles,
    get_kalshi_prediction,
    kalshi_event_parts,
    match_kalshi_event,
    merge_team_series,
    team_market_ticker,
)
from app.main import app

ESPN_NBA_ABBREVS = (
    "ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GS",
    "HOU", "IND", "LAC", "LAL", "MEM", "MIA", "MIL", "MIN", "NO", "NY",
    "OKC", "ORL", "PHI", "PHX", "POR", "SAC", "SA", "TOR", "UTAH", "WSH",
)

FIXTURES = Path(__file__).parent / "fixtures"
HOU_TICKER = "KXNBAGAME-26DEC23HOUPHI-HOU"
PHI_TICKER = "KXNBAGAME-26DEC23HOUPHI-PHI"


def test_candle_price_prefers_close_then_previous_then_tight_midpoint() -> None:
    assert candle_price({"price": {"close_dollars": "0.76", "previous_dollars": "0.70"}}) == 0.76
    assert candle_price({"price": {"close_dollars": None, "previous_dollars": "0.70"}}) == 0.70
    assert candle_price({
        "price": {"close_dollars": None, "previous_dollars": None},
        "yes_bid": {"close_dollars": "0.48"},
        "yes_ask": {"close_dollars": "0.52"},
    }) == 0.50


def test_candle_price_rejects_wide_or_empty_book() -> None:
    assert candle_price({
        "price": {"close_dollars": None, "previous_dollars": None},
        "yes_bid": {"close_dollars": "0.00"},
        "yes_ask": {"close_dollars": "1.00"},
    }) is None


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


def test_flat_endpoint_does_not_change_as_of() -> None:
    points = [{"ts": 100, "away_win_pct": 75.0, "home_win_pct": 25.0}]
    extended = append_flat_endpoint(points, end_ts=400)
    assert extended[-1] == {"ts": 400, "away_win_pct": 75.0, "home_win_pct": 25.0}


def test_houphi_candlestick_fixture_has_gapped_team_series() -> None:
    with gzip.open(FIXTURES / "kalshi_nba_houphi_candlesticks.json.gz", "rt") as handle:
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
    markets = json.loads((FIXTURES / "kalshi_nba_houphi_markets.json").read_text())["markets"]
    matched = match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=datetime(2026, 12, 24, 0, 30, tzinfo=timezone.utc),
        events=[{"event_ticker": markets[0]["event_ticker"], "markets": markets}],
    )
    assert matched["event_ticker"] == "KXNBAGAME-26DEC23HOUPHI"
    assert team_market_ticker(matched["event_ticker"], "HOU") == HOU_TICKER


def test_aliases_map_espn_nba_abbreviations_onto_kalshi() -> None:
    assert canonical_nba_abbrev("GS") == "GSW"
    assert canonical_nba_abbrev("GSW") == "GSW"
    assert canonical_nba_abbrev("NO") == "NOP"
    assert canonical_nba_abbrev("NY") == "NYK"
    assert canonical_nba_abbrev("SA") == "SAS"
    assert canonical_nba_abbrev("WSH") == "WAS"
    assert canonical_nba_abbrev("WAS") == "WAS"
    assert canonical_nba_abbrev("UTAH") == "UTA"
    assert canonical_nba_abbrev("UTA") == "UTA"


@pytest.mark.parametrize("abbrev", ESPN_NBA_ABBREVS)
def test_aliases_cover_espn_abbreviation(abbrev: str) -> None:
    mapped = canonical_nba_abbrev(abbrev)
    assert mapped
    assert mapped == canonical_nba_abbrev(mapped)


def test_postponed_game_matches_within_three_days() -> None:
    matched = match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=datetime(2026, 12, 26, 0, 30, tzinfo=timezone.utc),
        events=[{"event_ticker": "KXNBAGAME-26DEC23HOUPHI", "markets": []}],
    )
    assert matched["event_ticker"] == "KXNBAGAME-26DEC23HOUPHI"


def test_kalshi_event_parts_returns_new_york_date_and_canonical_sides() -> None:
    assert kalshi_event_parts("KXNBAGAME-26DEC23HOUPHI") == (date(2026, 12, 23), "HOU", "PHI")
    assert kalshi_event_parts("KXNBAGAME-26DEC23GSWLAC") == (date(2026, 12, 23), "GSW", "LAC")
    assert kalshi_event_parts("KXNBAGAME-26DEC23UTANYK") == (date(2026, 12, 23), "UTA", "NYK")
    assert kalshi_event_parts("KXNBAGAME-26DEC23CLEWAS") == (date(2026, 12, 23), "CLE", "WAS")
    assert kalshi_event_parts("not-a-ticker") is None


def test_team_market_ticker_emits_kalshi_abbreviations() -> None:
    event = "KXNBAGAME-26DEC23HOUPHI"
    assert team_market_ticker(event, "HOU") == f"{event}-HOU"
    gs_event = "KXNBAGAME-26DEC23GSWLAC"
    assert team_market_ticker(gs_event, "GS") == f"{gs_event}-GSW"
    assert team_market_ticker(gs_event, "GSW") == f"{gs_event}-GSW"
    was_event = "KXNBAGAME-26DEC23CLEWAS"
    assert team_market_ticker(was_event, "WSH") == f"{was_event}-WAS"
    ny_event = "KXNBAGAME-26DEC23UTANYK"
    assert team_market_ticker(ny_event, "NY") == f"{ny_event}-NYK"
    assert team_market_ticker(ny_event, "UTAH") == f"{ny_event}-UTA"
    sa_event = "KXNBAGAME-26DEC23SASBKN"
    assert team_market_ticker(sa_event, "SA") == f"{sa_event}-SAS"
    no_event = "KXNBAGAME-26DEC23OKCNOP"
    assert team_market_ticker(no_event, "NO") == f"{no_event}-NOP"


def test_match_prefers_exact_new_york_date_over_nearby_event() -> None:
    matched = match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=datetime(2026, 12, 24, 0, 30, tzinfo=timezone.utc),
        events=[
            {"event_ticker": "KXNBAGAME-26DEC22HOUPHI", "markets": []},
            {"event_ticker": "KXNBAGAME-26DEC23HOUPHI", "markets": []},
        ],
    )
    assert matched["event_ticker"] == "KXNBAGAME-26DEC23HOUPHI"


def test_match_maps_espn_gs_wsh_utah_onto_kalshi_tickers() -> None:
    matched = match_kalshi_event(
        away="GS",
        home="LAC",
        kickoff=datetime(2026, 12, 24, 3, 30, tzinfo=timezone.utc),
        events=[{"event_ticker": "KXNBAGAME-26DEC23GSWLAC", "markets": []}],
    )
    assert matched["event_ticker"] == "KXNBAGAME-26DEC23GSWLAC"
    matched = match_kalshi_event(
        away="CLE",
        home="WSH",
        kickoff=datetime(2026, 12, 24, 0, 0, tzinfo=timezone.utc),
        events=[{"event_ticker": "KXNBAGAME-26DEC23CLEWAS", "markets": []}],
    )
    assert matched["event_ticker"] == "KXNBAGAME-26DEC23CLEWAS"
    matched = match_kalshi_event(
        away="UTAH",
        home="NY",
        kickoff=datetime(2026, 12, 24, 0, 30, tzinfo=timezone.utc),
        events=[{"event_ticker": "KXNBAGAME-26DEC23UTANYK", "markets": []}],
    )
    assert matched["event_ticker"] == "KXNBAGAME-26DEC23UTANYK"


def test_match_returns_none_when_teams_or_date_do_not_fit() -> None:
    kickoff = datetime(2026, 12, 24, 0, 30, tzinfo=timezone.utc)
    assert match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=kickoff,
        events=[{"event_ticker": "KXNBAGAME-26DEC23DALPHI", "markets": []}],
    ) is None
    assert match_kalshi_event(
        away="HOU",
        home="PHI",
        kickoff=kickoff,
        events=[{"event_ticker": "KXNBAGAME-26DEC19HOUPHI", "markets": []}],
    ) is None


client = TestClient(app)
EVENT_ID = "401910179"
KICKOFF_ISO = "2026-12-24T00:30Z"
KICKOFF_TS = int(datetime(2026, 12, 24, 0, 30, tzinfo=timezone.utc).timestamp())
FIXTURE_NOW = datetime(2026, 12, 23, 9, 49, 25, tzinfo=timezone.utc)
FIXTURE_NOW_TS = int(FIXTURE_NOW.timestamp())
THREE_DAYS = 3 * 24 * 60 * 60
OPEN_TS = int(datetime(2026, 12, 18, 20, 36, 6, tzinfo=timezone.utc).timestamp())


def setup_function() -> None:
    clear_game_detail_cache()
    clear_kalshi_prediction_cache()


def _scheduled_payload() -> dict:
    return json.loads((FIXTURES / "espn_nba_summary_scheduled_houphi.json").read_text())


def scheduled_detail():
    return normalize_espn_summary(
        _scheduled_payload(),
        espn_event_id=EVENT_ID,
        fetched_at="2026-12-23T01:49:25-08:00",
    )


def live_detail():
    return scheduled_detail().model_copy(update={"status": "live"})


def _candlestick_fixture() -> dict:
    with gzip.open(FIXTURES / "kalshi_nba_houphi_candlesticks.json.gz", "rt") as handle:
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
    return json.loads((FIXTURES / "kalshi_nba_houphi_markets.json").read_text())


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

    class _Client(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(
        "app.domains.nba.kalshi_prediction.httpx.AsyncClient",
        _Client,
    )
    monkeypatch.setattr(
        "app.domains.nba.game_detail.fetch_espn_summary",
        AsyncMock(return_value=_scheduled_payload()),
    )
    monkeypatch.setattr(
        "app.domains.nba.game_detail.get_rotowire_starters_for_matchup",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.domains.nba.game_detail._fetch_prior_game_summaries",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.domains.nba.game_detail.get_scoreboard_for_date",
        AsyncMock(side_effect=RuntimeError("scoreboard unused")),
    )
    monkeypatch.setattr(
        "app.domains.nba.kalshi_prediction._utc_now",
        lambda: FIXTURE_NOW,
    )
    return kalshi


def test_scheduled_detail_exposes_espn_iso_kickoff_and_alternate_colors() -> None:
    detail = scheduled_detail()
    assert detail.game_date == "2026-12-24"
    assert detail.kickoff == KICKOFF_ISO
    assert detail.away.abbrev == "HOU"
    assert detail.home.abbrev == "PHI"
    assert detail.away.alternate_color == "#000000"
    assert detail.home.alternate_color == "#E01234"


def test_kalshi_prediction_route_404_for_invalid_id() -> None:
    response = client.get("/api/nba/games/bad-id/kalshi-prediction")
    assert response.status_code == 404
    assert response.json()["detail"] == "Game not found"
    assert response.headers["cache-control"] == "no-store"


def test_kalshi_prediction_route_502_when_espn_fails() -> None:
    with patch(
        "app.domains.nba.routes.get_kalshi_prediction",
        new=AsyncMock(side_effect=RuntimeError("espn down")),
    ):
        response = client.get("/api/nba/games/401910179/kalshi-prediction")
    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"


def test_live_game_returns_not_pregame() -> None:
    with patch(
        "app.domains.nba.kalshi_prediction.get_game_detail",
        new=AsyncMock(return_value=live_detail()),
    ):
        payload = asyncio.run(get_kalshi_prediction("401910179"))
    assert payload.unavailable_reason == "not_pregame"
    assert payload.timeline == []
    assert payload.as_of is None


def test_failed_refresh_returns_last_success() -> None:
    first = asyncio.run(get_kalshi_prediction("401910179"))
    assert first.unavailable_reason is None
    with patch(
        "app.domains.nba.kalshi_prediction.fetch_kalshi_candles",
        new=AsyncMock(side_effect=TimeoutError("kalshi")),
    ):
        second = asyncio.run(get_kalshi_prediction("401910179"))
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
            "app.domains.nba.kalshi_prediction.fetch_kalshi_candles",
            new=counted_fetch,
        ):
            await asyncio.gather(
                get_kalshi_prediction("401910179"),
                get_kalshi_prediction("401910179"),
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
    response = client.get(f"/api/nba/games/{EVENT_ID}/kalshi-prediction")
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
    response = client.get(f"/api/nba/games/{EVENT_ID}/kalshi-prediction")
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
    response = client.get(f"/api/nba/games/{EVENT_ID}/kalshi-prediction")
    assert response.status_code == 200
    assert response.json()["unavailable_reason"] == "kalshi_error"


def test_page_boundary_candle_is_kept_once(_mock_prediction_io: _KalshiHttp) -> None:
    boundary = _mock_prediction_io.pages[0]["end_ts"]
    duplicate = {
        "end_period_ts": boundary,
        "price": {"close_dollars": "0.55", "previous_dollars": "0.55"},
        "yes_bid": {"close_dollars": "0.54"},
        "yes_ask": {"close_dollars": "0.56"},
    }
    for page in _mock_prediction_io.pages:
        for market in page["body"]["markets"]:
            market["candlesticks"].append(duplicate)
    candles = asyncio.run(
        fetch_kalshi_candles(
            [HOU_TICKER, PHI_TICKER],
            start_ts=OPEN_TS,
            end_ts=FIXTURE_NOW_TS,
        )
    )
    for ticker in (HOU_TICKER, PHI_TICKER):
        timestamps = [int(candle["end_period_ts"]) for candle in candles[ticker]]
        assert timestamps == sorted(set(timestamps))
        assert timestamps.count(boundary) == 1


def test_series_stops_at_kickoff_even_if_later_candles_exist(
    monkeypatch: pytest.MonkeyPatch,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    after_kickoff = datetime(2026, 12, 24, 1, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(
        "app.domains.nba.kalshi_prediction._utc_now",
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
    assert starts[0] == OPEN_TS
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
    monkeypatch.setattr("app.domains.nba.kalshi_prediction._utc_now", lambda: later)
    _mock_prediction_io.candle_requests.clear()
    payload = asyncio.run(get_kalshi_prediction(EVENT_ID))
    assert payload.unavailable_reason is None
    refresh_starts = [
        int(request["start_ts"]) for request in _mock_prediction_io.candle_requests
    ]
    assert refresh_starts
    assert min(refresh_starts) > first_start
    assert min(refresh_starts) >= int(later.timestamp()) - 15 * 60


def test_unavailable_reasons_are_logged_separately(
    caplog: pytest.LogCaptureFixture,
    _mock_prediction_io: _KalshiHttp,
) -> None:
    caplog.set_level(logging.INFO)
    with patch(
        "app.domains.nba.kalshi_prediction.get_game_detail",
        new=AsyncMock(return_value=live_detail()),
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
