"""NFL Novig uses the same public event page and allowlisted market query as NBA."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from src.scrapers.nba import nba_novig
from src.scrapers.nfl import nfl_novig as nv


def _trading_page(*event_ids: str) -> dict[str, Any]:
    return {
        "sections": [
            {
                "content": {
                    "components": [
                        {
                            "type": "game_event_card",
                            "eventId": event_id,
                            "league": "NFL",
                            "awayTeam": {"id": "a", "name": "KC"},
                            "homeTeam": {"id": "h", "name": "BUF"},
                            "scoreboard": {
                                "title": "KC @ BUF",
                                "status": "OPEN_PREGAME",
                            },
                        }
                        for event_id in event_ids
                    ]
                }
            }
        ]
    }


def test_fetch_nfl_events_uses_trading_page() -> None:
    session = MagicMock()
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = _trading_page("e1")
    session.get.return_value = response
    events = nv.fetch_nfl_events(session)
    assert events[0]["id"] == "e1"
    assert events[0]["game"]["league"] == "NFL"
    assert session.get.call_args.args[0].endswith("/trading/NFL/page")
    session.post.assert_not_called()


def test_event_markets_query_matches_nba_allowlist() -> None:
    assert nv._EVENT_MARKETS_QUERY == nba_novig._EVENT_MARKETS_QUERY
    assert "$eventId: uuid" in nv._EVENT_MARKETS_QUERY
    assert "orders" not in nv._EVENT_MARKETS_QUERY


def test_fetch_event_markets_posts_allowlisted_operation(monkeypatch) -> None:
    captured: dict[str, Any] = {}

    def fake_graphql(_session, query, variables=None, **kwargs):
        captured["query"] = query
        captured["variables"] = variables
        captured["operation_name"] = kwargs.get("operation_name")
        return {"data": {"event": [{"markets": [{"id": "m1", "type": "PASSING_YARDS"}]}]}}

    monkeypatch.setattr(nv, "graphql", fake_graphql)
    markets = nv.fetch_event_markets(MagicMock(), "evt-1")
    assert markets[0]["id"] == "m1"
    assert captured["operation_name"] == "EventMarkets_Query"
    assert captured["variables"]["eventId"] == "evt-1"
    assert captured["query"] == nba_novig._EVENT_MARKETS_QUERY


def test_extract_props_reads_player_full_name() -> None:
    markets = [
        {
            "id": "m1",
            "type": "PASSING_YARDS",
            "strike": 275.5,
            "player": {"id": "p1", "full_name": "Patrick Mahomes"},
            "outcomes": [
                {"description": "Over 275.5", "available": 0.48},
                {"description": "Under 275.5", "available": 0.52},
            ],
        }
    ]
    rows = nv.extract_props(markets)
    assert len(rows) == 1
    assert rows[0]["player"] == "Patrick Mahomes"
    assert rows[0]["stat"] == "passing_yards"
    assert nv.PROP_TYPE_TO_STAT["INTERCEPTIONS_THROWN"] == "interceptions"
    assert nv.PROP_TYPE_TO_STAT["PASSING_AND_RUSHING_YARDS"] == "passing_rushing_yards"
    assert rows[0]["line"] == 275.5
    assert rows[0]["is_main"] is True
