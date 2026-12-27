"""Setup dates and market lookup use the Eastern slate date."""

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.domains.nba.schemas_prop_board import (
    NbaPropBoardBookChip,
    NbaPropBoardResponse,
    NbaPropBoardRow,
)
from app.domains.nba.simulation.assemble import (
    ET,
    _game_odds,
    _market_from_odds,
    _prop_quotes,
    _stale_books,
    _starter_keys,
    quotes_for_book,
    slate_et_date,
)


def test_utc_game_date_uses_the_eastern_tip_date() -> None:
    detail = SimpleNamespace(
        game_date="2026-12-26",
        kickoff="2026-12-26T01:00Z",
    )
    assert slate_et_date(detail) == "2026-12-25"


def test_afternoon_tip_keeps_the_same_eastern_date() -> None:
    detail = SimpleNamespace(
        game_date="2026-12-25",
        kickoff="2026-12-25T20:00Z",
    )
    assert slate_et_date(detail) == "2026-12-25"


def test_projected_starter_matches_a_generation_suffix() -> None:
    starters = [SimpleNamespace(name="Derrick Jones", gtd=False)]
    keys = _starter_keys(starters, {"derrick jones jr."})
    assert "derrick jones jr." in keys
    assert keys["derrick jones jr."].name == "Derrick Jones"


def test_market_prefers_a_book_that_has_both_spread_and_total() -> None:
    odds = {
        "by_book": {
            "draftkings": {"home_spread": -5.5, "total": None, "game_total": None},
            "fliff": {"home_spread": -5.5, "total": 228.5, "game_total": 228.5},
        }
    }
    market = _market_from_odds(odds, None)
    assert market == {"margin": 5.5, "total": 228.5}


def _underdog_board(*, american: int | None = -127) -> NbaPropBoardResponse:
    return NbaPropBoardResponse(
        as_of=datetime(2026, 12, 27, tzinfo=timezone.utc),
        rows=[
            NbaPropBoardRow(
                player_key="player-a",
                player_name="Player A",
                stat="points",
                market_label="Points",
                side="over",
                line=10.5,
                anchor=NbaPropBoardBookChip(
                    book="underdog",
                    american=american,
                    line=10.5,
                ),
            )
        ],
    )


@pytest.mark.asyncio
async def test_underdog_prop_quotes_use_the_stored_american(monkeypatch) -> None:
    async def fake_board(book, game_id=None):
        assert book == "underdog"
        return _underdog_board(american=-127)

    monkeypatch.setattr(
        "app.domains.nba.simulation.assemble.get_nba_prop_board",
        fake_board,
    )
    quotes, same, unavailable = await _prop_quotes(
        {"espn_event_id": "401910198"},
        "underdog",
    )
    assert unavailable is False
    assert quotes == [
        {
            "kind": "prop",
            "player_key": "player-a",
            "player_name": "Player A",
            "stat": "points",
            "side": "over",
            "line": 10.5,
            "american": -127,
            "book": "underdog",
        }
    ]
    assert same[("player-a", "points", "over", 10.5)] == [
        {"book": "underdog", "american": -127, "line": 10.5}
    ]


@pytest.mark.asyncio
async def test_underdog_prop_without_an_american_is_skipped(monkeypatch) -> None:
    async def fake_board(book, game_id=None):
        return _underdog_board(american=None)

    monkeypatch.setattr(
        "app.domains.nba.simulation.assemble.get_nba_prop_board",
        fake_board,
    )
    quotes, _same, unavailable = await _prop_quotes(
        {"espn_event_id": "401910198"},
        "underdog",
    )
    assert unavailable is False
    assert quotes == []


@pytest.mark.asyncio
async def test_quotes_for_underdog_are_not_rejected(monkeypatch) -> None:
    async def fake_board(book, game_id=None):
        return _underdog_board(american=-139)

    monkeypatch.setattr(
        "app.domains.nba.simulation.assemble.get_nba_prop_board",
        fake_board,
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.assemble._stale_books",
        lambda: set(),
    )
    packed = await quotes_for_book(
        {
            "espn_event_id": "401910198",
            "_odds": {"by_book": {}, "as_of": None},
        },
        "underdog",
        score_targeted=False,
    )
    assert packed["quotes"][0]["book"] == "underdog"
    assert packed["quotes"][0]["american"] == -139


@pytest.mark.asyncio
async def test_setup_books_include_underdog_when_the_board_has_rows(monkeypatch) -> None:
    today = datetime.now(ET).date().isoformat()
    detail = SimpleNamespace(
        espn_event_id="401910198",
        kickoff=f"{today}T20:00:00-05:00",
        game_date=today,
        away=SimpleNamespace(abbrev="BKN"),
        home=SimpleNamespace(abbrev="NYK"),
    )

    async def fake_today():
        return SimpleNamespace(as_of="2026-12-27T18:00:00Z", book_boards=[], games=[])

    async def fake_board(book, game_id=None):
        if book == "underdog":
            return _underdog_board()
        return NbaPropBoardResponse(
            as_of=datetime(2026, 12, 27, tzinfo=timezone.utc),
            rows=[],
        )

    monkeypatch.setattr(
        "app.domains.nba.simulation.assemble.get_today_odds",
        fake_today,
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.assemble.get_nba_prop_board",
        fake_board,
    )
    packed = await _game_odds(detail)
    assert "underdog" in packed["books"]


def test_dfs_books_are_stale_only_when_their_prop_board_is_stale(monkeypatch) -> None:
    def fake_boards(league, kind):
        if kind == "prop":
            return [
                {"book": "underdog", "stale": False},
                {"book": "prizepicks", "stale": False},
                {"book": "draftkings", "stale": False},
            ]
        return [
            {"book": "underdog", "stale": True},
            {"book": "prizepicks", "stale": True},
            {"book": "draftkings", "stale": True},
        ]

    monkeypatch.setattr(
        "app.domains.nba.simulation.assemble.ODDS_PROPLINE_LEAGUES",
        frozenset({"nba"}),
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.assemble.get_boards",
        fake_boards,
    )
    stale = _stale_books()
    assert "underdog" not in stale
    assert "prizepicks" not in stale
    assert "draftkings" in stale
