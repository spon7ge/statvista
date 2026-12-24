"""Board stale flags are available without changing get_quotes."""

from __future__ import annotations

import httpx

from app.core import odds_api


def test_get_boards_returns_stale_flags(monkeypatch) -> None:
    odds_api.clear_memo()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "quotes": [{"book": "draftkings", "kind": "prop"}],
                "boards": [
                    {
                        "book": "draftkings",
                        "kind": "prop",
                        "stale": True,
                    }
                ],
            },
        )

    monkeypatch.setattr(
        odds_api,
        "client",
        lambda: httpx.Client(transport=httpx.MockTransport(handler)),
    )
    boards = odds_api.get_boards("nba", "prop")
    assert boards == [{"book": "draftkings", "kind": "prop", "stale": True}]
    quotes = odds_api.get_quotes("nba", "prop")
    assert quotes == [{"book": "draftkings", "kind": "prop"}]


def test_get_boards_and_get_quotes_share_one_request(monkeypatch) -> None:
    odds_api.clear_memo()
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(
            200,
            json={
                "quotes": [{"book": "draftkings", "kind": "prop"}],
                "boards": [{"book": "draftkings", "kind": "prop", "stale": False}],
            },
        )

    monkeypatch.setattr(
        odds_api,
        "client",
        lambda: httpx.Client(transport=httpx.MockTransport(handler)),
    )
    odds_api.get_quotes("nba", "prop")
    odds_api.get_boards("nba", "prop")
    assert calls["n"] == 1
