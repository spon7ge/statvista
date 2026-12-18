from datetime import datetime, timezone

import pytest

from app.domains.nba.prop_board_cluster import BoardQuote
from app.domains.tennis.prop_board import (
    UnknownBoardBookError,
    collect_board_quotes,
    get_tennis_prop_board,
    resolve_board_book,
)
from app.domains.tennis.prop_board_form import HitContext


@pytest.fixture(autouse=True)
def _no_espn_headshots(monkeypatch):
    async def empty(_names):
        return {}

    monkeypatch.setattr("app.domains.tennis.prop_board.headshots_by_player", empty)


@pytest.mark.asyncio
async def test_board_attaches_an_espn_headshot(monkeypatch):
    quotes = [
        BoardQuote("Jannik Sinner", "jannik sinner", "aces", 8.5, "prizepicks", None, None),
    ]
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.collect_board_quotes",
        lambda: (quotes, {}, {}),
    )
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.load_hit_context",
        lambda: HitContext({}, {}, True),
    )

    async def shots(names):
        assert list(names) == ["Jannik Sinner"]
        return {"jannik sinner": "https://a.espncdn.com/i/headshots/tennis/players/full/3623.png"}

    monkeypatch.setattr("app.domains.tennis.prop_board.headshots_by_player", shots)

    board = await get_tennis_prop_board("prizepicks")

    assert board.rows[0].headshot_url == (
        "https://a.espncdn.com/i/headshots/tennis/players/full/3623.png"
    )


@pytest.mark.asyncio
async def test_anchor_book_keeps_only_identical_player_stat_and_line(monkeypatch):
    quotes = [
        BoardQuote("Swiatek", "iga swiatek", "aces", 6.5, "prizepicks", None, None),
        BoardQuote("Swiatek", "iga swiatek", "aces", 6.5, "draftkings", -110, -110),
        BoardQuote("Swiatek", "iga swiatek", "aces", 7.5, "fanduel", -105, -115),
        BoardQuote(
            "Swiatek", "iga swiatek", "double_faults", 3.5, "draftkings", -110, -110
        ),
    ]
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.collect_board_quotes",
        lambda: (quotes, {}, {}),
    )
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.load_hit_context",
        lambda: HitContext({}, {}, True),
    )

    board = await get_tennis_prop_board("prizepicks")

    keys = {(row.stat, row.line) for row in board.rows}
    assert keys == {("aces", 6.5)}
    row = next(row for row in board.rows if row.side == "over")
    assert row.player_name == "Swiatek"
    assert row.market_label == "Over 6.5 Aces"
    assert row.anchor.book == "prizepicks"
    assert row.anchor.american == -137
    assert [book.book for book in row.books] == ["draftkings"]
    assert row.hit_l5 is None
    assert row.team_abbrev is None


@pytest.mark.asyncio
async def test_board_omits_props_once_the_listed_start_has_passed(monkeypatch):
    future = datetime(2099, 1, 1, tzinfo=timezone.utc)
    past = datetime(2020, 1, 1, tzinfo=timezone.utc)
    quotes = [
        BoardQuote("Later", "later player", "aces", 5.5, "prizepicks", None, None),
        BoardQuote("Started", "started player", "aces", 5.5, "prizepicks", None, None),
        BoardQuote("Unlisted", "unlisted player", "games_won", 12.5, "prizepicks", None, None),
    ]
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.collect_board_quotes",
        lambda: (
            quotes,
            {"later player": future, "started player": past},
            {},
        ),
    )
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.load_hit_context",
        lambda: HitContext({}, {}, True),
    )

    board = await get_tennis_prop_board("prizepicks")

    assert {row.player_name for row in board.rows} == {"Later", "Unlisted"}


@pytest.mark.asyncio
async def test_board_fills_l5_and_h2h_from_match_logs(monkeypatch):
    quotes = [
        BoardQuote("Swiatek", "iga swiatek", "aces", 6.5, "prizepicks", None, None),
    ]
    recent = {
        "season": 2026,
        "date": "2026-05-01",
        "match_num": 1,
        "opponent": "Ann Li",
        "opponent_key": "ann li",
        "played": True,
        "stats": {"aces": 8},
    }
    earlier = {**recent, "season": 2025, "date": "2025-12-01", "stats": {"aces": 1}}
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.collect_board_quotes",
        lambda: (quotes, {}, {"iga swiatek": "Ann Li"}),
    )
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.load_hit_context",
        lambda: HitContext(
            current={"iga swiatek": [recent]},
            h2h={"iga swiatek": [recent, earlier]},
            unavailable=False,
        ),
    )

    board = await get_tennis_prop_board("prizepicks")

    over = next(row for row in board.rows if row.side == "over")
    assert over.hit_l5 == 100
    assert over.hit_l10 == 100
    assert over.hit_l15 == 100
    assert over.hit_h2h == 50
    assert over.opponent_abbrev == "Ann Li"
    assert board.warnings == []


def test_betmgm_is_unknown_book():
    with pytest.raises(UnknownBoardBookError):
        resolve_board_book("betmgm")


def test_collect_board_quotes_loads_every_scraped_tennis_book(monkeypatch):
    calls: list[tuple[str, str]] = []

    def rows_for(book: str, stat_field: str):
        def fetch(league: str, **_kwargs):
            calls.append((book, league))
            return [
                {
                    "player_name": "Iga Swiatek",
                    stat_field: "Aces",
                    "side": "over",
                    "line_score": 6.5,
                    "american_price": -110,
                    "start_time": "2099-01-01T18:00:00Z",
                },
                {
                    "player_name": "Iga Swiatek",
                    stat_field: "Aces",
                    "side": "under",
                    "line_score": 6.5,
                    "american_price": -110,
                },
            ]

        return fetch

    for book in ("prophetx", "novig"):
        monkeypatch.setattr(
            f"app.domains.tennis.prop_board.fetch_latest_{book}",
            rows_for(book, "stat_name"),
        )
    for book in ("pinnacle", "draftkings", "fanduel", "kalshi", "bovada"):
        monkeypatch.setattr(
            f"app.domains.tennis.prop_board.fetch_latest_{book}",
            rows_for(book, "market_type"),
        )
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.fetch_latest_prizepicks",
        lambda league: calls.append(("prizepicks", league))
        or [
            {
                "player_name": "Iga Swiatek",
                "stat_type": "Aces",
                "line_score": 6.5,
                "odds_type": "standard",
            }
        ],
    )
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.fetch_latest_underdog",
        lambda league: calls.append(("underdog", league)) or [],
    )

    quotes, starts, _opponents = collect_board_quotes()

    assert calls == [
        ("prophetx", "tennis"),
        ("novig", "tennis"),
        ("pinnacle", "tennis"),
        ("draftkings", "tennis"),
        ("fanduel", "tennis"),
        ("kalshi", "tennis"),
        ("bovada", "tennis"),
        ("prizepicks", "tennis"),
        ("underdog", "tennis"),
    ]
    assert {quote.book for quote in quotes} == {
        "prophetx",
        "novig",
        "pinnacle",
        "draftkings",
        "fanduel",
        "kalshi",
        "bovada",
        "prizepicks",
    }
    assert {quote.stat for quote in quotes} == {"aces"}
    assert starts["iga swiatek"] == datetime(2099, 1, 1, 18, 0, tzinfo=timezone.utc)
