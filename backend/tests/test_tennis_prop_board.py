from datetime import datetime, timezone

import pytest

from app.core import odds_api
from app.core.odds_snapshots import fetch_latest_game
from app.domains.tennis.prop_board import (
    UnknownBoardBookError,
    collect_board_quotes,
    fair_pct_for_cluster,
    get_tennis_prop_board,
    resolve_board_book,
)
from app.domains.tennis.prop_board_form import HitContext
from app.domains.tennis.schemas_prop_board import TennisBoardQuote


@pytest.fixture(autouse=True)
def _no_espn_headshots(monkeypatch):
    async def empty(_names):
        return {}

    monkeypatch.setattr("app.domains.tennis.prop_board.headshots_by_player", empty)


def test_default_book_is_draftkings():
    assert resolve_board_book(None) == "draftkings"


def test_fair_pct_devigs_the_other_side_of_the_line():
    quotes = [
        TennisBoardQuote("Iga", "iga", "total_games", 22.5, "draftkings", "over", -110, "Aryna", None),
        TennisBoardQuote("Iga", "iga", "total_games", 22.5, "draftkings", "under", -110, "Aryna", None),
        TennisBoardQuote("Iga", "iga", "total_games", 22.5, "prophetx", "over", -150, "Aryna", None),
        TennisBoardQuote("Iga", "iga", "total_games", 22.5, "prophetx", "under", 130, "Aryna", None),
        TennisBoardQuote("Iga", "iga", "moneyline", None, "draftkings", "win", -150, "Aryna Sabalenka", None),
        TennisBoardQuote("Aryna", "aryna sabalenka", "moneyline", None, "draftkings", "win", 130, "Iga Swiatek", None),
        TennisBoardQuote("Iga", "iga", "games_won", 12.5, "prizepicks", "over", None, "Aryna", None),
        TennisBoardQuote("Iga", "iga", "games_spread", -3.5, "draftkings", "cover", -110, "Aryna Sabalenka", None),
        TennisBoardQuote("Aryna", "aryna sabalenka", "games_spread", 3.5, "draftkings", "cover", -110, "Iga", None),
    ]
    from app.domains.tennis.prop_board import TennisCluster

    total = TennisCluster("Iga", "iga", "total_games", 22.5, "over", tuple(quotes[:4:2]))
    assert fair_pct_for_cluster(total, quotes) == 54
    moneyline = TennisCluster("Iga", "iga", "moneyline", None, "win", tuple(quotes[4:5]))
    assert fair_pct_for_cluster(moneyline, quotes) == 58
    dfs = TennisCluster("Iga", "iga", "games_won", 12.5, "over", tuple(quotes[6:7]))
    assert fair_pct_for_cluster(dfs, quotes) is None
    spread = TennisCluster("Iga", "iga", "games_spread", -3.5, "cover", tuple(quotes[7:8]))
    assert fair_pct_for_cluster(spread, quotes) == 50


@pytest.mark.asyncio
async def test_board_builds_moneyline_spread_and_total_rows(monkeypatch):
    quotes = [
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "moneyline", None, "draftkings", "win", -150, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "games_spread", -3.5, "draftkings", "cover", -110, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "total_games", 22.5, "draftkings", "over", -110, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "total_games", 22.5, "draftkings", "under", -110, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "games_won", 12.5, "prizepicks", "over", None, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "games_won", 12.5, "prizepicks", "under", None, "vs", "2099-01-01T18:00:00Z"),
        TennisBoardQuote("Iga Swiatek", "iga swiatek", "aces", 6.5, "draftkings", "over", -110, "vs", "2099-01-01T18:00:00Z"),
    ]
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.collect_board_quotes",
        lambda: (quotes, {"iga swiatek": datetime(2099, 1, 1, 18, tzinfo=timezone.utc)}, {"iga swiatek": "Opponent"}),
    )
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.load_hit_context",
        lambda: HitContext({}, {}, True),
    )

    board = await get_tennis_prop_board("draftkings")
    stats = {(row.stat, row.side, row.line) for row in board.rows}
    assert ("moneyline", "win", None) in stats
    assert ("games_spread", "cover", -3.5) in stats
    assert ("total_games", "over", 22.5) in stats
    assert ("total_games", "under", 22.5) in stats
    assert ("games_won", "over", 12.5) not in stats
    assert all(row.stat != "aces" for row in board.rows)
    ml = next(row for row in board.rows if row.stat == "moneyline")
    assert ml.market_label == "Moneyline"
    assert ml.anchor.american == -150


@pytest.mark.asyncio
async def test_board_attaches_an_espn_headshot(monkeypatch):
    quotes = [
        TennisBoardQuote(
            "Jannik Sinner",
            "jannik sinner",
            "games_won",
            12.5,
            "draftkings",
            "over",
            -110,
            "Opponent",
            "2099-01-01T18:00:00Z",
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

    async def shots(names):
        assert list(names) == ["Jannik Sinner"]
        return {"jannik sinner": "https://a.espncdn.com/i/headshots/tennis/players/full/3623.png"}

    monkeypatch.setattr("app.domains.tennis.prop_board.headshots_by_player", shots)

    board = await get_tennis_prop_board("draftkings")

    assert board.rows[0].headshot_url == (
        "https://a.espncdn.com/i/headshots/tennis/players/full/3623.png"
    )


@pytest.mark.asyncio
async def test_anchor_book_keeps_only_identical_player_stat_and_line(monkeypatch):
    quotes = [
        TennisBoardQuote("Swiatek", "iga swiatek", "games_won", 12.5, "draftkings", "over", -110, None, None),
        TennisBoardQuote("Swiatek", "iga swiatek", "games_won", 12.5, "fanduel", "over", -105, None, None),
        TennisBoardQuote("Swiatek", "iga swiatek", "games_won", 13.5, "fanduel", "over", -115, None, None),
        TennisBoardQuote("Swiatek", "iga swiatek", "total_games", 22.5, "fanduel", "over", -110, None, None),
    ]
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.collect_board_quotes",
        lambda: (quotes, {}, {}),
    )
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.load_hit_context",
        lambda: HitContext({}, {}, True),
    )

    board = await get_tennis_prop_board("draftkings")

    keys = {(row.stat, row.line) for row in board.rows}
    assert keys == {("games_won", 12.5)}
    row = next(row for row in board.rows if row.side == "over")
    assert row.player_name == "Swiatek"
    assert row.market_label == "Over 12.5 Games Won"
    assert row.anchor.book == "draftkings"
    assert row.anchor.american == -110
    assert [book.book for book in row.books] == ["fanduel"]
    assert row.hit_l5 is None


@pytest.mark.asyncio
async def test_board_omits_props_once_the_listed_start_has_passed(monkeypatch):
    future = datetime(2099, 1, 1, tzinfo=timezone.utc)
    past = datetime(2020, 1, 1, tzinfo=timezone.utc)
    quotes = [
        TennisBoardQuote("Later", "later player", "games_won", 12.5, "draftkings", "over", -110, None, None),
        TennisBoardQuote("Started", "started player", "games_won", 12.5, "draftkings", "over", -110, None, None),
        TennisBoardQuote("Unlisted", "unlisted player", "games_won", 12.5, "draftkings", "over", -110, None, None),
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

    board = await get_tennis_prop_board("draftkings")

    assert {row.player_name for row in board.rows} == {"Later", "Unlisted"}


@pytest.mark.asyncio
async def test_board_fills_l5_and_h2h_from_match_logs(monkeypatch):
    quotes = [
        TennisBoardQuote("Swiatek", "iga swiatek", "games_won", 12.5, "draftkings", "over", -110, None, None),
    ]
    recent = {
        "season": 2026,
        "date": "2026-05-01",
        "match_num": 1,
        "opponent": "Ann Li",
        "opponent_key": "ann li",
        "played": True,
        "stats": {"games_won": 13},
    }
    earlier = {**recent, "season": 2025, "date": "2025-12-01", "stats": {"games_won": 8}}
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

    board = await get_tennis_prop_board("draftkings")

    over = next(row for row in board.rows if row.side == "over")
    assert over.hit_l5 == 100
    assert over.hit_l10 == 100
    assert over.hit_l15 == 100
    assert over.hit_h2h == 50
    assert over.opponent_abbrev == "Ann Li"
    assert board.warnings == []


@pytest.mark.asyncio
async def test_prizepicks_games_won_uses_minus_137_when_price_is_missing(monkeypatch):
    quotes = [
        TennisBoardQuote("Swiatek", "iga swiatek", "games_won", 12.5, "prizepicks", "over", None, None, None),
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

    assert board.rows[0].anchor.american == -137
    assert board.rows[0].anchor.over_american == -137


def test_betmgm_is_unknown_book():
    with pytest.raises(UnknownBoardBookError):
        resolve_board_book("betmgm")


def test_collect_board_quotes_loads_game_and_games_won_quotes(monkeypatch):
    calls = []

    def game_rows(book):
        def fetch(book_name, league="tennis"):
            calls.append((book_name, league, "game"))
            return [{
                "team": "Iga Swiatek",
                "home_team": "Opponent",
                "away_team": "Iga Swiatek",
                "market_type": "moneyline",
                "side": "away",
                "points": None,
                "american_price": -150,
                "start_time": "2099-01-01T18:00:00Z",
            }]
        return fetch

    monkeypatch.setattr("app.domains.tennis.prop_board.fetch_latest_game", game_rows("draftkings"))
    for name in (
        "fetch_latest_prizepicks",
        "fetch_latest_underdog",
        "fetch_latest_pinnacle",
        "fetch_latest_draftkings",
        "fetch_latest_fanduel",
        "fetch_latest_kalshi",
        "fetch_latest_prophetx",
        "fetch_latest_novig",
        "fetch_latest_bovada",
        "fetch_latest_polymarket",
    ):
        monkeypatch.setattr(f"app.domains.tennis.prop_board.{name}", lambda league="tennis", **_k: [])

    quotes, starts, opponents = collect_board_quotes()
    assert quotes[0].stat == "moneyline"
    assert quotes[0].side == "win"
    assert quotes[0].player_name == "Iga Swiatek"
    assert opponents["iga swiatek"] == "Opponent"
    assert starts["iga swiatek"] == datetime(2099, 1, 1, 18, 0, tzinfo=timezone.utc)
    assert ("draftkings", "tennis", "game") in calls
    assert ("polymarket", "tennis", "game") in calls


def test_collect_board_quotes_requests_polymarket_main_lines(monkeypatch):
    seen: dict[str, object] = {}

    def polymarket(league: str = "tennis", **kwargs):
        seen["league"] = league
        seen["kwargs"] = kwargs
        return []

    monkeypatch.setattr(
        "app.domains.tennis.prop_board.fetch_latest_game",
        lambda book_name, league="tennis": [],
    )
    _stub_empty_prop_fetchers(monkeypatch)
    monkeypatch.setattr("app.domains.tennis.prop_board.fetch_latest_polymarket", polymarket)

    collect_board_quotes()

    assert seen == {"league": "tennis", "kwargs": {"mains_only": True}}


_PROP_FETCHERS = (
    "fetch_latest_prizepicks",
    "fetch_latest_underdog",
    "fetch_latest_pinnacle",
    "fetch_latest_draftkings",
    "fetch_latest_fanduel",
    "fetch_latest_kalshi",
    "fetch_latest_prophetx",
    "fetch_latest_novig",
    "fetch_latest_bovada",
    "fetch_latest_polymarket",
)


def _stub_empty_prop_fetchers(monkeypatch):
    for name in _PROP_FETCHERS:
        monkeypatch.setattr(
            f"app.domains.tennis.prop_board.{name}",
            lambda league="tennis", **_k: [],
        )


_EXCHANGE_TEAM_COLUMNS = {
    "away_team",
    "home_team",
    "start_time",
    "market_type",
    "side",
    "team",
    "points",
    "american_price",
    "event_id",
}


def _game_quote(**overrides):
    row = {
        "team": "Iga Swiatek",
        "home_team": "Opponent",
        "away_team": "Iga Swiatek",
        "market_type": "moneyline",
        "side": "away",
        "points": None,
        "american_price": -150,
        "start_time": "2099-01-01T18:00:00Z",
        "event_id": "swiatek-opponent",
    }
    row.update(overrides)
    extra = set(row) - _EXCHANGE_TEAM_COLUMNS
    if extra:
        raise AssertionError(f"game quote has non-production fields: {sorted(extra)}")
    return row


def test_collect_maps_spread_to_each_players_handicap(monkeypatch):
    def fetch(book_name, league="tennis"):
        if book_name != "draftkings":
            return []
        return [
            _game_quote(market_type="spread", side="away", points=-3.5, american_price=-110),
            _game_quote(
                team="Opponent",
                market_type="spread",
                side="home",
                points=3.5,
                american_price=-110,
            ),
        ]

    monkeypatch.setattr("app.domains.tennis.prop_board.fetch_latest_game", fetch)
    _stub_empty_prop_fetchers(monkeypatch)

    quotes, _starts, _opponents = collect_board_quotes()
    mapped = {(quote.player_name, quote.stat, quote.side, quote.line) for quote in quotes}
    assert mapped == {
        ("Iga Swiatek", "games_spread", "cover", -3.5),
        ("Opponent", "games_spread", "cover", 3.5),
    }


def test_collect_emits_totals_for_both_players(monkeypatch):
    def fetch(book_name, league="tennis"):
        if book_name != "draftkings":
            return []
        return [
            _game_quote(team=None, market_type="total", side="over", points=22.5, american_price=-110),
            _game_quote(team=None, market_type="total", side="under", points=22.5, american_price=-115),
        ]

    monkeypatch.setattr("app.domains.tennis.prop_board.fetch_latest_game", fetch)
    _stub_empty_prop_fetchers(monkeypatch)

    quotes, _starts, _opponents = collect_board_quotes()
    mapped = {(quote.player_name, quote.stat, quote.side, quote.line) for quote in quotes}
    assert mapped == {
        ("Iga Swiatek", "total_games", "over", 22.5),
        ("Opponent", "total_games", "over", 22.5),
        ("Iga Swiatek", "total_games", "under", 22.5),
        ("Opponent", "total_games", "under", 22.5),
    }


def test_collect_drops_set_spread_market(monkeypatch):
    def fetch(book_name, league="tennis"):
        if book_name != "draftkings":
            return []
        return [_game_quote(market_type="set_spread", side="away", points=-1.5, american_price=-110)]

    monkeypatch.setattr("app.domains.tennis.prop_board.fetch_latest_game", fetch)
    _stub_empty_prop_fetchers(monkeypatch)

    quotes, _starts, _opponents = collect_board_quotes()
    assert quotes == []


def test_collect_drops_set_spread_on_production_row_shape(monkeypatch):
    def fetch(book_name, league="tennis"):
        if book_name != "polymarket":
            return []
        return [
            _game_quote(
                market_type="set_spread",
                side="away",
                points=-1.5,
                american_price=-110,
            )
        ]

    monkeypatch.setattr("app.domains.tennis.prop_board.fetch_latest_game", fetch)
    _stub_empty_prop_fetchers(monkeypatch)

    quotes, _starts, _opponents = collect_board_quotes()
    assert quotes == []
    assert all(quote.stat != "games_spread" for quote in quotes)


def test_collect_drops_total_sets_on_production_row_shape(monkeypatch):
    def fetch(book_name, league="tennis"):
        if book_name != "polymarket":
            return []
        return [
            _game_quote(
                team=None,
                market_type="total_sets",
                side="over",
                points=2.5,
                american_price=-110,
            )
        ]

    monkeypatch.setattr("app.domains.tennis.prop_board.fetch_latest_game", fetch)
    _stub_empty_prop_fetchers(monkeypatch)

    quotes, _starts, _opponents = collect_board_quotes()
    assert quotes == []
    assert all(quote.stat != "total_games" for quote in quotes)


def test_fetch_latest_game_returns_only_production_full_game_markets(monkeypatch):
    odds_api.clear_memo()
    quotes = [
        {
            "book": "polymarket",
            "kind": "game",
            "quote_key": "spread",
            "market_raw": "spread",
            "side": "away",
            "line": -3.5,
            "price_american": -110,
            "is_main": True,
            "book_event_id": "swiatek-opponent",
            "home_team": "Opponent",
            "away_team": "Iga Swiatek",
            "team": "Iga Swiatek",
            "subject_name": "Iga Swiatek",
            "start_time": "2099-01-01T18:00:00Z",
            "scraped_at": "2026-12-20T18:00:00+00:00",
            "changed_at": "2026-12-20T18:00:00+00:00",
        },
        {
            "book": "polymarket",
            "kind": "game",
            "quote_key": "set-spread",
            "market_raw": "set_spread",
            "side": "away",
            "line": -1.5,
            "price_american": -110,
            "is_main": True,
            "book_event_id": "swiatek-opponent",
            "home_team": "Opponent",
            "away_team": "Iga Swiatek",
            "team": "Iga Swiatek",
            "subject_name": "Iga Swiatek",
            "start_time": "2099-01-01T18:00:00Z",
            "scraped_at": "2026-12-20T18:00:00+00:00",
            "changed_at": "2026-12-20T18:00:00+00:00",
        },
        {
            "book": "polymarket",
            "kind": "game",
            "quote_key": "total-sets",
            "market_raw": "total_sets",
            "side": "over",
            "line": 2.5,
            "price_american": -110,
            "is_main": True,
            "book_event_id": "swiatek-opponent",
            "home_team": "Opponent",
            "away_team": "Iga Swiatek",
            "team": None,
            "subject_name": None,
            "start_time": "2099-01-01T18:00:00Z",
            "scraped_at": "2026-12-20T18:00:00+00:00",
            "changed_at": "2026-12-20T18:00:00+00:00",
        },
    ]

    def handler(request):
        import httpx

        return httpx.Response(200, json={"quotes": quotes})

    import httpx

    monkeypatch.setattr(odds_api, "_http", httpx.Client(transport=httpx.MockTransport(handler)))
    rows = fetch_latest_game("polymarket", "tennis")
    assert {row["market_type"] for row in rows} == {"spread"}
    assert set(rows[0]) == _EXCHANGE_TEAM_COLUMNS
    assert rows[0]["points"] == -3.5


def test_collect_keeps_dfs_total_games_and_drops_sportsbook_total_games_props(monkeypatch):
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.fetch_latest_game",
        lambda book_name, league="tennis": [],
    )
    _stub_empty_prop_fetchers(monkeypatch)
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.fetch_latest_prizepicks",
        lambda league="tennis": [
            {
                "player_name": "Iga Swiatek",
                "stat_type": "Total Games",
                "line_score": 22.5,
                "odds_type": "standard",
                "home_team": "Opponent",
                "away_team": "Iga Swiatek",
            }
        ],
    )
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.fetch_latest_underdog",
        lambda league="tennis": [
            {
                "player_name": "Iga Swiatek",
                "stat_name": "games_played",
                "side": "over",
                "line_score": 21.5,
                "american_price": -110,
                "home_team": "Opponent",
                "away_team": "Iga Swiatek",
            }
        ],
    )
    monkeypatch.setattr(
        "app.domains.tennis.prop_board.fetch_latest_draftkings",
        lambda league="tennis": [
            {
                "player_name": "Iga Swiatek",
                "market_type": "Total Games",
                "side": "over",
                "line_score": 22.5,
                "american_price": -110,
            },
            {
                "player_name": "Iga Swiatek",
                "market_type": "Total Games",
                "side": "under",
                "line_score": 22.5,
                "american_price": -110,
            },
        ],
    )

    quotes, _starts, _opponents = collect_board_quotes()
    books_and_stats = {(quote.book, quote.stat, quote.side, quote.line) for quote in quotes}
    assert ("prizepicks", "total_games", "over", 22.5) in books_and_stats
    assert ("prizepicks", "total_games", "under", 22.5) in books_and_stats
    assert ("underdog", "total_games", "over", 21.5) in books_and_stats
    assert all(quote.book != "draftkings" for quote in quotes)
