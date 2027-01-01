import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from app.domains.betting.player_match_keys import match_player_key
from app.domains.nba.prop_board_cluster import BoardQuote
from app.domains.nfl.prop_board import (
    UnknownBoardBookError,
    clear_board_cache,
    collect_board_quotes,
    get_nfl_prop_board,
    resolve_board_book,
)
from app.domains.nfl.prop_board_form import HitContext, PlayerProfile


@pytest.fixture(autouse=True)
def _clear_boards():
    clear_board_cache()
    yield
    clear_board_cache()


async def _empty_roster():
    return {}


def _roster_player(name: str, team: str, espn_id: str = "1") -> dict:
    return {
        "espn_id": espn_id,
        "position": "QB",
        "team_abbrev": team,
        "headshot_url": f"https://example/{espn_id}.png",
        "name": name,
    }


@pytest.mark.asyncio
async def test_anchor_book_keeps_only_identical_player_stat_and_line(monkeypatch):
    quotes = [
        BoardQuote("Mahomes", "patrick mahomes", "passing_yards", 275.5, "prizepicks", None, None),
        BoardQuote(
            "Mahomes", "patrick mahomes", "passing_yards", 275.5, "draftkings", -110, -110
        ),
        BoardQuote("Mahomes", "patrick mahomes", "passing_yards", 280.5, "fanduel", -105, -115),
        BoardQuote(
            "Mahomes", "patrick mahomes", "rushing_yards", 24.5, "draftkings", -110, -110
        ),
    ]
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.collect_board_quotes",
        lambda: (quotes, {}),
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.load_hit_context",
        lambda: HitContext({}, {}, {}, False),
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.get_nfl_player_index",
        _empty_roster,
    )

    board = await get_nfl_prop_board("prizepicks")

    keys = {(row.stat, row.line) for row in board.rows}
    assert keys == {("passing_yards", 275.5)}
    row = next(row for row in board.rows if row.side == "over")
    assert row.player_name == "Mahomes"
    assert row.market_label == "Over 275.5 Passing Yards"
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
        BoardQuote("Later", "later player", "passing_yards", 200.5, "prizepicks", None, None),
        BoardQuote("Started", "started player", "passing_yards", 200.5, "prizepicks", None, None),
        BoardQuote("Unlisted", "unlisted player", "receptions", 4.5, "prizepicks", None, None),
    ]
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.collect_board_quotes",
        lambda: (
            quotes,
            {"later player": future, "started player": past},
        ),
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.get_nfl_player_index",
        _empty_roster,
    )

    board = await get_nfl_prop_board("prizepicks")

    assert {row.player_name for row in board.rows} == {"Later", "Unlisted"}


def _nix_games() -> list[dict]:
    return [
        {
            "season": 2026,
            "week": week,
            "opponent": "LAC",
            "date": f"2026-12-{week:02d}",
            "home_away": "home",
            "played": True,
            "stats": {"passing_yards": 300},
        }
        for week in range(10, 15)
    ]


@pytest.mark.asyncio
async def test_board_fills_l5_through_h2h_from_this_season(monkeypatch):
    quotes = [
        BoardQuote("Bo Nix", "bo nix", "passing_yards", 249.5, "prizepicks", None, None),
    ]
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.collect_board_quotes",
        lambda: (quotes, {}),
    )
    games = _nix_games()
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.load_hit_context",
        lambda: HitContext(
            current={"bo nix": games},
            h2h={"bo nix": games},
            profiles={
                "bo nix": PlayerProfile(
                    "DEN", "LAC", "away", "https://example/nix.png", "401873140"
                )
            },
            unavailable=False,
        ),
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.get_nfl_player_index",
        _empty_roster,
    )

    board = await get_nfl_prop_board("prizepicks")

    row = next(item for item in board.rows if item.side == "over")
    assert (row.hit_l5, row.hit_l10, row.hit_l15, row.hit_h2h) == (100, 100, 100, 100)
    assert row.team_abbrev == "DEN"
    assert row.opponent_abbrev == "LAC"
    assert row.headshot_url == "https://example/nix.png"
    assert row.game_id == "401873140"
    assert row.hits_l10 is not None and row.hits_l10.hits == 5 and row.hits_l10.n == 5
    assert [game.value for game in row.last10] == [300, 300, 300, 300, 300]
    assert row.season_avg == 300.0
    assert board.warnings == []


@pytest.mark.asyncio
async def test_missing_logs_leave_hit_rates_empty(monkeypatch):
    quotes = [
        BoardQuote("Bo Nix", "bo nix", "passing_yards", 249.5, "prizepicks", None, None),
    ]
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.collect_board_quotes",
        lambda: (quotes, {}),
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.load_hit_context",
        lambda: HitContext({}, {}, {}, True),
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.get_nfl_player_index",
        _empty_roster,
    )

    board = await get_nfl_prop_board("prizepicks")

    row = next(item for item in board.rows if item.side == "over")
    assert row.hit_l5 is None
    assert row.hit_h2h is None
    assert board.warnings == ["gamelogs_unavailable"]


@pytest.mark.asyncio
async def test_board_matches_a_suffixed_book_name_to_the_log(monkeypatch):
    quotes = [
        BoardQuote("Aaron Jones Sr.", "aaron jones sr.", "rushing_yards", 33.5, "prizepicks", None, None),
        BoardQuote("Matt Hibner", "matt hibner", "receptions", 2.5, "prizepicks", None, None),
    ]
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.collect_board_quotes",
        lambda: (quotes, {}),
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.load_hit_context",
        lambda: HitContext(
            current={
                "aaron jones": [_game(14, "rushing_yards", 40)],
                "matthew hibner": [_game(14, "receptions", 4)],
            },
            h2h={
                "aaron jones": [_game(14, "rushing_yards", 40, opponent="LAC")],
                "matthew hibner": [_game(14, "receptions", 4, opponent="LAC")],
            },
            profiles={
                "aaron jones": PlayerProfile("MIN", "LAC", "away", None),
                "matthew hibner": PlayerProfile("WAS", "LAC", "home", None),
            },
            unavailable=False,
        ),
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.get_nfl_player_index",
        _empty_roster,
    )

    board = await get_nfl_prop_board("prizepicks")

    jones = next(row for row in board.rows if row.player_name == "Aaron Jones Sr." and row.side == "over")
    hibner = next(row for row in board.rows if row.player_name == "Matt Hibner" and row.side == "over")
    assert jones.hit_l5 == 100
    assert jones.opponent_abbrev == "LAC"
    assert hibner.hit_l5 == 100
    assert match_player_key("Michael Carter II") != match_player_key("Michael Carter")


@pytest.mark.asyncio
async def test_board_stamps_roster_team_when_week_logs_miss(monkeypatch):
    quotes = [
        BoardQuote("Drew Allar", "drew allar", "passing_yards", 194.5, "prizepicks", None, None),
        BoardQuote("D.J. Moore", "d.j. moore", "receiving_yards", 60.5, "prizepicks", None, None),
        BoardQuote("Cameron Ward", "cameron ward", "passing_yards", 220.5, "prizepicks", None, None),
        BoardQuote(
            "Andres Borregales",
            "andres borregales",
            "field_goals_made",
            1.5,
            "prizepicks",
            None,
            None,
        ),
        BoardQuote(
            "NY Giants D/ST",
            "ny giants d/st",
            "sacks",
            2.5,
            "prizepicks",
            None,
            None,
        ),
        BoardQuote(
            "LA Chargers D/ST",
            "la chargers d/st",
            "sacks",
            2.5,
            "prizepicks",
            None,
            None,
        ),
    ]
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.collect_board_quotes",
        lambda: (quotes, {}),
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.load_hit_context",
        lambda: HitContext({}, {}, {}, False),
    )

    async def roster():
        return {
            "drew allar": _roster_player("Drew Allar", "PIT", "11"),
            "dj moore": _roster_player("DJ Moore", "CHI", "12"),
            "cam ward": _roster_player("Cam Ward", "TEN", "13"),
            "andy borregales": _roster_player("Andy Borregales", "NE", "14"),
            "charvarius ward": _roster_player("Charvarius Ward", "SF", "15"),
        }

    monkeypatch.setattr("app.domains.nfl.prop_board.get_nfl_player_index", roster)

    board = await get_nfl_prop_board("prizepicks")
    by_name = {row.player_name: row for row in board.rows if row.side == "over"}

    assert by_name["Drew Allar"].team_abbrev == "PIT"
    assert by_name["Drew Allar"].headshot_url == "https://example/11.png"
    assert by_name["D.J. Moore"].team_abbrev == "CHI"
    assert by_name["Cameron Ward"].team_abbrev == "TEN"
    assert by_name["Andres Borregales"].team_abbrev == "NE"
    assert by_name["NY Giants D/ST"].team_abbrev == "NYG"
    assert by_name["LA Chargers D/ST"].team_abbrev == "LAC"


@pytest.mark.asyncio
async def test_week_log_team_wins_over_roster_team(monkeypatch):
    quotes = [
        BoardQuote("Bo Nix", "bo nix", "passing_yards", 249.5, "prizepicks", None, None),
    ]
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.collect_board_quotes",
        lambda: (quotes, {}),
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.load_hit_context",
        lambda: HitContext(
            current={},
            h2h={},
            profiles={"bo nix": PlayerProfile("DEN", "LAC", "away", "https://example/nix.png")},
            unavailable=False,
        ),
    )

    async def roster():
        return {"bo nix": _roster_player("Bo Nix", "NYJ", "99")}

    monkeypatch.setattr("app.domains.nfl.prop_board.get_nfl_player_index", roster)

    board = await get_nfl_prop_board("prizepicks")
    row = next(item for item in board.rows if item.side == "over")
    assert row.team_abbrev == "DEN"
    assert row.headshot_url == "https://example/nix.png"


def _game(week: int, stat: str, value: int, opponent: str = "LAC") -> dict:
    return {
        "season": 2026,
        "week": week,
        "opponent": opponent,
        "date": f"2026-12-{week:02d}",
        "home_away": "away",
        "played": True,
        "stats": {stat: value},
    }


def test_betmgm_is_a_board_book():
    assert resolve_board_book("betmgm") == "betmgm"


def test_caesars_is_unknown_book():
    with pytest.raises(UnknownBoardBookError):
        resolve_board_book("caesars")


def test_polymarket_is_a_board_book():
    assert resolve_board_book("polymarket") == "polymarket"


def test_collect_board_quotes_loads_every_scraped_nfl_book(monkeypatch):
    calls: list[tuple[str, str]] = []

    def rows_for(book: str, stat_field: str):
        def fetch(league: str, **_kwargs):
            calls.append((book, league))
            return [
                {
                    "player_name": "Patrick Mahomes",
                    stat_field: "Passing Yards",
                    "side": "over",
                    "line_score": 275.5,
                    "american_price": -110,
                    "start_time": "2099-01-01T18:00:00Z",
                },
                {
                    "player_name": "Patrick Mahomes",
                    stat_field: "Passing Yards",
                    "side": "under",
                    "line_score": 275.5,
                    "american_price": -110,
                },
            ]

        return fetch

    for book in ("prophetx", "novig"):
        monkeypatch.setattr(
            f"app.domains.nfl.prop_board.fetch_latest_{book}",
            rows_for(book, "stat_name"),
        )
    for book in ("pinnacle", "draftkings", "fanduel", "kalshi", "polymarket", "bovada"):
        monkeypatch.setattr(
            f"app.domains.nfl.prop_board.fetch_latest_{book}",
            rows_for(book, "market_type"),
        )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.fetch_latest_prizepicks",
        lambda league: calls.append(("prizepicks", league))
        or [
            {
                "player_name": "Patrick Mahomes",
                "stat_type": "Pass Yards",
                "line_score": 275.5,
                "odds_type": "standard",
            }
        ],
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.fetch_latest_underdog",
        lambda league: calls.append(("underdog", league)) or [],
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.fetch_latest_book_prop",
        lambda league, book: rows_for(book, "market_type")(league),
    )

    quotes, starts = collect_board_quotes()

    assert calls == [
        ("prophetx", "nfl"),
        ("novig", "nfl"),
        ("pinnacle", "nfl"),
        ("draftkings", "nfl"),
        ("fanduel", "nfl"),
        ("kalshi", "nfl"),
        ("polymarket", "nfl"),
        ("bovada", "nfl"),
        ("hardrock", "nfl"),
        ("fanatics", "nfl"),
        ("betmgm", "nfl"),
        ("betrivers", "nfl"),
        ("thescore", "nfl"),
        ("fliff", "nfl"),
        ("prizepicks", "nfl"),
        ("underdog", "nfl"),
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
        "prizepicks",
    }
    assert {quote.stat for quote in quotes} == {"passing_yards"}
    assert starts["patrick mahomes"] == datetime(2099, 1, 1, 18, 0, tzinfo=timezone.utc)


def test_collect_board_quotes_requests_polymarket_main_lines(monkeypatch):
    seen: dict[str, object] = {}

    def empty(league: str, **_kwargs):
        return []

    def polymarket(league: str, **kwargs):
        seen["league"] = league
        seen["kwargs"] = kwargs
        return []

    for book in ("prophetx", "novig"):
        monkeypatch.setattr(f"app.domains.nfl.prop_board.fetch_latest_{book}", empty)
    for book in ("pinnacle", "draftkings", "fanduel", "kalshi", "bovada"):
        monkeypatch.setattr(f"app.domains.nfl.prop_board.fetch_latest_{book}", empty)
    monkeypatch.setattr("app.domains.nfl.prop_board.fetch_latest_polymarket", polymarket)
    monkeypatch.setattr("app.domains.nfl.prop_board.fetch_latest_prizepicks", empty)
    monkeypatch.setattr("app.domains.nfl.prop_board.fetch_latest_underdog", empty)

    collect_board_quotes()

    assert seen == {"league": "nfl", "kwargs": {"mains_only": True}}


def _mock_board(monkeypatch, *, starts=None, unavailable=False, books=("prizepicks",)):
    """Stand-in odds, logs and roster. Returns how often the odds were read."""
    calls = {"n": 0}
    quotes = [
        BoardQuote("Bo Nix", "bo nix", "passing_yards", 249.5, book, -110, -110)
        for book in books
    ]

    def collect():
        calls["n"] += 1
        return quotes, starts or {}

    monkeypatch.setattr("app.domains.nfl.prop_board.collect_board_quotes", collect)
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.load_hit_context",
        lambda: HitContext({}, {}, {}, unavailable),
    )
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.get_nfl_player_index", _empty_roster
    )
    return calls


@pytest.mark.asyncio
async def test_visitors_share_one_board_build_per_book(monkeypatch):
    calls = _mock_board(monkeypatch, books=("prizepicks", "draftkings"))

    boards = await asyncio.gather(
        *(get_nfl_prop_board("prizepicks") for _ in range(5))
    )
    again = await get_nfl_prop_board("prizepicks")
    other = await get_nfl_prop_board("draftkings")

    assert calls["n"] == 2
    assert all(board == again for board in boards)
    assert {row.anchor.book for row in again.rows} == {"prizepicks"}
    assert {row.anchor.book for row in other.rows} == {"draftkings"}


@pytest.mark.asyncio
async def test_board_is_rebuilt_after_thirty_seconds(monkeypatch):
    calls = _mock_board(monkeypatch)
    clock = {"now": 1_000.0}
    monkeypatch.setattr(
        "app.domains.nfl.prop_board.time.monotonic", lambda: clock["now"]
    )

    await get_nfl_prop_board("prizepicks")
    clock["now"] += 29
    await get_nfl_prop_board("prizepicks")
    assert calls["n"] == 1
    clock["now"] += 1
    await get_nfl_prop_board("prizepicks")
    assert calls["n"] == 2


@pytest.mark.asyncio
async def test_cached_board_drops_a_game_after_kickoff(monkeypatch):
    clock = {"now": datetime(2026, 12, 27, 17, 50, tzinfo=timezone.utc)}
    kickoff = clock["now"] + timedelta(seconds=10)

    class _Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock["now"].astimezone(tz)

    monkeypatch.setattr("app.domains.nfl.prop_board.datetime", _Clock)
    calls = _mock_board(monkeypatch, starts={"bo nix": kickoff})

    before = await get_nfl_prop_board("prizepicks")
    clock["now"] = kickoff
    after = await get_nfl_prop_board("prizepicks")

    assert len(before.rows) == 2
    assert after.rows == []
    assert calls["n"] == 1


@pytest.mark.asyncio
async def test_board_without_game_logs_is_not_cached(monkeypatch):
    calls = _mock_board(monkeypatch, unavailable=True)

    first = await get_nfl_prop_board("prizepicks")
    await get_nfl_prop_board("prizepicks")

    assert first.warnings == ["gamelogs_unavailable"]
    assert calls["n"] == 2
