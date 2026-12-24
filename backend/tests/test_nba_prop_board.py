from datetime import datetime, timezone

import pytest

from app.domains.nba.prop_board import (
    UnknownBoardBookError,
    clear_board_quote_cache,
    collect_board_quotes,
    get_nba_prop_board,
    resolve_board_book,
)
from app.domains.nba.prop_board_cluster import BoardQuote


@pytest.fixture(autouse=True)
def _clear_quotes():
    clear_board_quote_cache()
    yield
    clear_board_quote_cache()


@pytest.mark.asyncio
async def test_anchor_book_keeps_only_identical_player_stat_and_line(monkeypatch):
    quotes = [
        BoardQuote("Tatum", "jayson tatum", "points", 27.5, "prizepicks", None, None),
        BoardQuote(
            "Tatum", "jayson tatum", "points", 27.5, "draftkings", -110, -110
        ),
        BoardQuote("Tatum", "jayson tatum", "points", 28.5, "fanduel", -105, -115),
        BoardQuote(
            "Tatum", "jayson tatum", "rebounds", 8.5, "draftkings", -110, -110
        ),
    ]
    monkeypatch.setattr(
        "app.domains.nba.prop_board.collect_board_quotes",
        lambda: quotes,
    )
    monkeypatch.setattr(
        "app.domains.nba.prop_board.load_enrichment",
        lambda *_: ({}, [], set()),
    )

    board = await get_nba_prop_board("prizepicks")

    keys = {(row.stat, row.line) for row in board.rows}
    assert keys == {("points", 27.5)}
    row = next(row for row in board.rows if row.side == "over")
    assert row.anchor.book == "prizepicks"
    assert row.anchor.american == -137
    assert [book.book for book in row.books] == ["draftkings"]


@pytest.mark.asyncio
async def test_board_omits_props_once_the_game_has_started(monkeypatch):
    future = datetime(2099, 1, 1, tzinfo=timezone.utc)
    past = datetime(2020, 1, 1, tzinfo=timezone.utc)
    quotes = [
        BoardQuote("Later", "later player", "points", 20.5, "prizepicks", None, None),
        BoardQuote("Started", "started player", "points", 20.5, "prizepicks", None, None),
        BoardQuote("Live", "live player", "points", 20.5, "prizepicks", None, None),
        BoardQuote("Wilson", "aja wilson", "points", 22.5, "prizepicks", None, None),
    ]
    monkeypatch.setattr(
        "app.domains.nba.prop_board.collect_board_quotes",
        lambda: quotes,
    )
    monkeypatch.setattr(
        "app.domains.nba.prop_board.load_enrichment",
        lambda *_: (
            {
                "later player": {
                    "game_start_at": future,
                    "game_status": "scheduled",
                },
                "started player": {
                    "game_start_at": past,
                    "game_status": "scheduled",
                },
                "live player": {
                    "game_start_at": future,
                    "game_status": "live",
                },
            },
            [],
            set(),
        ),
    )

    board = await get_nba_prop_board("prizepicks")

    assert {row.player_name for row in board.rows} == {"Later"}


@pytest.mark.asyncio
async def test_game_id_keeps_one_game_when_the_same_teams_play_twice(monkeypatch):
    future = datetime(2099, 1, 1, tzinfo=timezone.utc)
    quotes = [
        BoardQuote("First", "first player", "points", 20.5, "prizepicks", None, None),
        BoardQuote("Second", "second player", "points", 20.5, "prizepicks", None, None),
    ]
    monkeypatch.setattr("app.domains.nba.prop_board.collect_board_quotes", lambda: quotes)
    monkeypatch.setattr(
        "app.domains.nba.prop_board.load_enrichment",
        lambda *_: (
            {
                "first player": {
                    "game_id": "401111111",
                    "game_start_at": future,
                    "game_status": "scheduled",
                },
                "second player": {
                    "game_id": "401222222",
                    "game_start_at": future,
                    "game_status": "scheduled",
                },
            },
            [],
            set(),
        ),
    )

    board = await get_nba_prop_board("prizepicks", game_id="401111111")

    assert {row.player_name for row in board.rows} == {"First"}


@pytest.mark.asyncio
async def test_quote_collection_is_reused_within_thirty_seconds(monkeypatch):
    calls = {"n": 0}

    def collect():
        calls["n"] += 1
        return [
            BoardQuote("Later", "later player", "points", 20.5, "prizepicks", None, None)
        ]

    monkeypatch.setattr("app.domains.nba.prop_board.collect_board_quotes", collect)
    monkeypatch.setattr(
        "app.domains.nba.prop_board.load_enrichment",
        lambda *_: ({}, [], set()),
    )

    await get_nba_prop_board("prizepicks")
    await get_nba_prop_board("prizepicks")

    assert calls["n"] == 1


@pytest.mark.asyncio
async def test_odds_failure_returns_an_empty_board(monkeypatch):
    def collect():
        raise RuntimeError("odds down")

    monkeypatch.setattr("app.domains.nba.prop_board.collect_board_quotes", collect)

    board = await get_nba_prop_board("prizepicks")

    assert board.rows == []
    assert board.warnings == ["odds_unavailable"]


def test_betmgm_is_a_board_book():
    assert resolve_board_book("betmgm") == "betmgm"


def test_caesars_is_unknown_book():
    with pytest.raises(UnknownBoardBookError):
        resolve_board_book("caesars")


def test_polymarket_is_a_board_book():
    assert resolve_board_book("polymarket") == "polymarket"


def test_collect_board_quotes_loads_every_scraped_nba_book(monkeypatch):
    calls: list[tuple[str, str]] = []

    def rows_for(book: str, stat_field: str):
        def fetch(league: str, **_kwargs):
            calls.append((book, league))
            return [
                {
                    "player_name": "Jayson Tatum",
                    stat_field: "points",
                    "side": "over",
                    "line_score": 27.5,
                    "american_price": -110,
                },
                {
                    "player_name": "Jayson Tatum",
                    stat_field: "points",
                    "side": "under",
                    "line_score": 27.5,
                    "american_price": -110,
                },
            ]

        return fetch

    for book in ("prophetx", "novig"):
        monkeypatch.setattr(
            f"app.domains.nba.prop_board.fetch_latest_{book}",
            rows_for(book, "stat_name"),
        )
    for book in ("pinnacle", "draftkings", "fanduel", "kalshi", "polymarket", "bovada"):
        monkeypatch.setattr(
            f"app.domains.nba.prop_board.fetch_latest_{book}",
            rows_for(book, "market_type"),
        )
    monkeypatch.setattr(
        "app.domains.nba.prop_board.fetch_latest_prizepicks",
        lambda league: calls.append(("prizepicks", league)) or [],
    )
    monkeypatch.setattr(
        "app.domains.nba.prop_board.fetch_latest_underdog",
        lambda league: calls.append(("underdog", league)) or [],
    )
    monkeypatch.setattr(
        "app.domains.nba.prop_board.fetch_latest_book_prop",
        lambda league, book: rows_for(book, "market_type")(league),
    )

    quotes = collect_board_quotes()

    assert calls == [
        ("prophetx", "nba"),
        ("novig", "nba"),
        ("pinnacle", "nba"),
        ("draftkings", "nba"),
        ("fanduel", "nba"),
        ("kalshi", "nba"),
        ("polymarket", "nba"),
        ("bovada", "nba"),
        ("hardrock", "nba"),
        ("fanatics", "nba"),
        ("betmgm", "nba"),
        ("betrivers", "nba"),
        ("thescore", "nba"),
        ("fliff", "nba"),
        ("prizepicks", "nba"),
        ("underdog", "nba"),
    ]
    assert {quote.book for quote in quotes} == {
        "prophetx",
        "novig",
        "pinnacle",
        "draftkings",
        "fanduel",
        "kalshi",
        "polymarket",
        "bovada",
        "hardrock",
        "fanatics",
        "betmgm",
        "betrivers",
        "thescore",
        "fliff",
    }
    assert not hasattr(collect_board_quotes, "warnings")


def test_collect_board_quotes_requests_polymarket_main_lines(monkeypatch):
    seen: dict[str, object] = {}

    def empty(league: str, **_kwargs):
        return []

    def polymarket(league: str, **kwargs):
        seen["league"] = league
        seen["kwargs"] = kwargs
        return []

    for book in ("prophetx", "novig"):
        monkeypatch.setattr(f"app.domains.nba.prop_board.fetch_latest_{book}", empty)
    for book in ("pinnacle", "draftkings", "fanduel", "kalshi", "bovada"):
        monkeypatch.setattr(f"app.domains.nba.prop_board.fetch_latest_{book}", empty)
    monkeypatch.setattr("app.domains.nba.prop_board.fetch_latest_polymarket", polymarket)
    monkeypatch.setattr("app.domains.nba.prop_board.fetch_latest_prizepicks", empty)
    monkeypatch.setattr("app.domains.nba.prop_board.fetch_latest_underdog", empty)

    collect_board_quotes()

    assert seen == {"league": "nba", "kwargs": {"mains_only": True}}
