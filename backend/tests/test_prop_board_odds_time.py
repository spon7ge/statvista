import importlib
from datetime import datetime, timezone

import pytest

from app.core import odds_api
from app.domains.nba.prop_board import clear_board_quote_cache
from app.domains.nfl.prop_board_form import HitContext


@pytest.fixture(autouse=True)
def clear_cache():
    clear_board_quote_cache()
    yield
    clear_board_quote_cache()


def quote(league: str, book: str, side: str, scraped_at: str | None) -> dict:
    return {
        "league": league,
        "kind": "prop",
        "book": book,
        "book_event_id": "1",
        "subject_name": "Jayson Tatum",
        "market_raw": {"mlb": "hits", "nfl": "passing_yards"}.get(league, "points"),
        "side": side,
        "line": 1.5 if league == "mlb" else 27.5,
        "is_main": True,
        "price_american": -110,
        "scraped_at": scraped_at,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("league", ["nba", "nfl", "mlb", "wnba"])
@pytest.mark.parametrize(
    ("book", "expected"),
    [
        ("prizepicks", datetime(2026, 12, 27, 23, 10, tzinfo=timezone.utc)),
        ("underdog", datetime(2026, 12, 27, 23, 20, tzinfo=timezone.utc)),
        ("draftkings", datetime(2026, 12, 27, 23, 30, tzinfo=timezone.utc)),
    ],
)
async def test_board_reports_when_selected_book_odds_were_pulled(
    monkeypatch, league, book, expected
):
    module = importlib.import_module(f"app.domains.{league}.prop_board")
    quotes = [
        quote(league, "prizepicks", "pick", "2026-12-27T23:10:00Z"),
        quote(league, "underdog", "over", "2026-12-27T23:20:00Z"),
        quote(league, "underdog", "under", "2026-12-27T23:20:00Z"),
        quote(league, "draftkings", "over", "2026-12-27T23:30:00Z"),
        quote(league, "draftkings", "under", "2026-12-27T23:30:00Z"),
    ]
    monkeypatch.setattr(odds_api, "get_quotes", lambda *_args, **_kwargs: quotes)
    if league == "nfl":
        monkeypatch.setattr(
            module, "load_hit_context", lambda: HitContext({}, {}, {}, False)
        )
    elif league == "mlb":
        monkeypatch.setattr(module, "load_enrichment", lambda *_: ({}, {}, [], set()))
    else:
        monkeypatch.setattr(module, "load_enrichment", lambda *_: ({}, [], set()))

    get_board = getattr(module, f"get_{league}_prop_board")
    board = await get_board(book)

    assert board.rows
    assert board.odds_as_of == expected

    if league == "nba":
        for item in quotes:
            item["scraped_at"] = "2026-12-27T23:59:00Z"
        cached = await get_board(book)
        assert cached.odds_as_of == expected


@pytest.mark.asyncio
async def test_board_omits_pull_time_when_odds_have_no_timestamp(monkeypatch):
    module = importlib.import_module("app.domains.nba.prop_board")
    monkeypatch.setattr(
        odds_api,
        "get_quotes",
        lambda *_args, **_kwargs: [quote("nba", "prizepicks", "pick", None)],
    )
    monkeypatch.setattr(module, "load_enrichment", lambda *_: ({}, [], set()))

    board = await module.get_nba_prop_board("prizepicks")

    assert board.rows
    assert board.odds_as_of is None
