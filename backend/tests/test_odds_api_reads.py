"""Backend reads go through the odds API, one request per league and kind."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx

from app.core import odds_api
from app.core.odds_snapshots import (
    fetch_latest_bovada,
    fetch_latest_draftkings,
    fetch_latest_fanduel,
    fetch_latest_kalshi,
    fetch_latest_polymarket,
)


def _quote(**overrides):
    row = {
        "book": "draftkings",
        "kind": "prop",
        "quote_key": "k",
        "subject_name": "Austin Reaves",
        "market_raw": "player_points",
        "side": "over",
        "line": 24.5,
        "price_american": -110,
        "is_main": True,
        "book_event_id": "event-a",
        "scraped_at": "2026-06-01T18:00:00+00:00",
        "changed_at": "2026-06-01T18:05:00+00:00",
    }
    row.update(overrides)
    return row


def _transport(quotes, counter):
    def handler(request: httpx.Request) -> httpx.Response:
        counter.append(request.url.params["kind"])
        book = request.url.params.get("books")
        selected = quotes
        if book:
            selected = [quote for quote in quotes if quote["book"] == book]
        return httpx.Response(200, json={"quotes": selected})

    return httpx.MockTransport(handler)


def test_fetchers_keep_legacy_keys_and_types(monkeypatch):
    odds_api.clear_memo()
    calls: list[str] = []
    quotes = [
        _quote(),
        _quote(book="fanduel", quote_key="k2", price_american=-115, is_main=False, line=25.5),
    ]
    monkeypatch.setattr(odds_api, "_http", httpx.Client(transport=_transport(quotes, calls)))
    rows = fetch_latest_draftkings("nba")
    assert calls == ["prop"]
    assert rows[0]["player_name"] == "Austin Reaves"
    assert rows[0]["market_type"] == "player_points"
    assert rows[0]["line_score"] == 24.5
    assert isinstance(rows[0]["line_score"], float)
    assert rows[0]["american_price"] == -110
    assert isinstance(rows[0]["american_price"], int)
    assert isinstance(rows[0]["scraped_at"], datetime)
    assert rows[0]["scraped_at"].tzinfo == timezone.utc
    assert fetch_latest_fanduel("nba")[0]["player_name"] == "Austin Reaves"
    assert calls == ["prop"]


def test_one_request_per_league_and_kind(monkeypatch):
    odds_api.clear_memo()
    calls: list[str] = []
    monkeypatch.setattr(
        odds_api, "_http", httpx.Client(transport=_transport([_quote()], calls))
    )
    fetch_latest_draftkings("nba")
    fetch_latest_fanduel("nba")
    assert calls == ["prop"]


def test_api_down_returns_empty_and_logs_once(monkeypatch, caplog):
    odds_api.clear_memo()
    odds_api._last_unavailable = 0.0

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    monkeypatch.setattr(odds_api, "_http", httpx.Client(transport=httpx.MockTransport(handler)))
    with caplog.at_level("WARNING"):
        assert fetch_latest_draftkings("nba") == []
        odds_api.clear_memo()
        assert fetch_latest_fanduel("nba") == []
    assert caplog.text.count("odds_api_unavailable") == 1


def test_draftkings_and_fanduel_read_every_scraped_league(monkeypatch):
    odds_api.clear_memo()
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.params["league"])
        return httpx.Response(200, json={"quotes": []})

    monkeypatch.setattr(odds_api, "_http", httpx.Client(transport=httpx.MockTransport(handler)))
    assert fetch_latest_draftkings("mlb") == []
    assert fetch_latest_fanduel("nfl") == []
    assert seen == ["mlb", "nfl"]


def test_kalshi_and_bovada_props_use_the_book_columns(monkeypatch):
    odds_api.clear_memo()
    quotes = [
        _quote(book="kalshi", price_american=-105),
        _quote(book="bovada", quote_key="k2", price_american=-120, subject_name="Jayson Tatum"),
    ]
    monkeypatch.setattr(
        odds_api, "_http", httpx.Client(transport=_transport(quotes, []))
    )
    kalshi = fetch_latest_kalshi("nba")
    bovada = fetch_latest_bovada("nba")
    assert kalshi[0]["player_name"] == "Austin Reaves"
    assert kalshi[0]["american_price"] == -105
    assert bovada[0]["player_name"] == "Jayson Tatum"
    assert bovada[0]["market_type"] == "player_points"


def test_polymarket_props_use_the_book_columns(monkeypatch):
    odds_api.clear_memo()
    quotes = [
        _quote(book="polymarket", price_american=-108, market_raw="points"),
    ]
    monkeypatch.setattr(
        odds_api, "_http", httpx.Client(transport=_transport(quotes, []))
    )
    rows = fetch_latest_polymarket("nba")
    assert rows[0]["player_name"] == "Austin Reaves"
    assert rows[0]["american_price"] == -108
    assert rows[0]["market_type"] == "points"


def test_polymarket_props_mains_only_drops_alternate_lines(monkeypatch):
    odds_api.clear_memo()
    quotes = [
        _quote(
            book="polymarket",
            market_raw="points",
            line=19.5,
            price_american=-400,
            is_main=False,
        ),
    ]
    monkeypatch.setattr(
        odds_api, "_http", httpx.Client(transport=_transport(quotes, []))
    )
    assert fetch_latest_polymarket("nba", mains_only=True) == []


def test_polymarket_props_mains_only_keeps_the_main_line(monkeypatch):
    odds_api.clear_memo()
    quotes = [
        _quote(book="polymarket", market_raw="points", line=27.5, is_main=True),
        _quote(
            book="polymarket",
            quote_key="alt",
            market_raw="points",
            line=19.5,
            price_american=-400,
            is_main=False,
        ),
    ]
    monkeypatch.setattr(
        odds_api, "_http", httpx.Client(transport=_transport(quotes, []))
    )
    rows = fetch_latest_polymarket("nba", mains_only=True)
    assert [row["line_score"] for row in rows] == [27.5]
