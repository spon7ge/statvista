"""Closing quotes are memoized, and a down odds API returns an empty list."""

from __future__ import annotations

import httpx

from app.core import odds_api


def _outcome():
    return {
        "book": "prizepicks",
        "book_event_id": "event-a",
        "market_raw": "player_points",
        "subject_name": "Jayson Tatum",
        "side": "over",
        "home_team": "BOS",
        "away_team": "NYK",
        "open": {"quote_key": "open", "line": 25.5, "price_american": -120, "scraped_at": "2026-12-16T18:00:00+00:00"},
        "closing": {"quote_key": "close", "line": 26.5, "price_american": -115, "is_main": True, "scraped_at": "2026-12-17T00:00:00+00:00"},
        "moves": 1,
    }


def test_closing_memo_and_a_down_api(monkeypatch):
    odds_api.clear_memo()
    calls: list[float] = []
    clock = {"now": 0.0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(clock["now"])
        if clock["now"] >= 1000:
            return httpx.Response(503, json={"error": {"code": "store_unavailable", "message": "down"}})
        return httpx.Response(200, json={"outcomes": [_outcome()]})

    monkeypatch.setattr(odds_api, "_http", httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(odds_api.time, "monotonic", lambda: clock["now"])

    first = odds_api.get_closing_quotes(
        "nba",
        "2026-12-16",
        event_id="event-a",
        tip="2020-01-01T00:00:00+00:00",
    )
    clock["now"] = 700
    second = odds_api.get_closing_quotes(
        "nba",
        "2026-12-16",
        event_id="event-a",
        tip="2020-01-01T00:00:00+00:00",
    )
    assert first[0]["closing"]["line"] == 26.5
    assert second == first
    assert calls == [0.0]

    clock["now"] = 1000
    empty = odds_api.get_closing_quotes("nba", "2026-12-16")
    assert empty == []
    clock["now"] = 1001
    odds_api.get_closing_quotes("nba", "2026-12-16")
    assert calls == [0.0, 1000, 1001]


def test_closing_fetch_sends_kind_and_upcoming_and_caches_game_for_a_minute(monkeypatch):
    odds_api.clear_memo()
    seen: list[dict[str, str]] = []
    clock = {"now": 0.0}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(dict(request.url.params))
        return httpx.Response(200, json={"outcomes": [_outcome()]})

    monkeypatch.setattr(odds_api, "_http", httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(odds_api.time, "monotonic", lambda: clock["now"])

    odds_api.get_closing_quotes("nba", "2026-12-16")
    assert seen[0]["kind"] == "prop"
    assert seen[0].get("upcoming") in {None, "false"}

    odds_api.get_closing_quotes("nba", "2026-12-16", kind="game", upcoming=True)
    assert seen[1]["kind"] == "game"
    assert seen[1]["upcoming"] == "true"

    clock["now"] = 30
    odds_api.get_closing_quotes("nba", "2026-12-16", kind="game", upcoming=True)
    assert len(seen) == 2

    clock["now"] = 61
    odds_api.get_closing_quotes("nba", "2026-12-16", kind="game", upcoming=True)
    assert len(seen) == 3
