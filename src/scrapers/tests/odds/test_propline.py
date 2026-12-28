from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.odds import propline
from src.odds.propline import enabled_leagues, to_boards, upcoming_events

NOW = datetime(2026, 12, 24, 20, 0, tzinfo=timezone.utc)
SEEN = "2026-12-24T19:59:00Z"


def _outcome(name: str, price: int | None = -110, point: float | None = None, **extra) -> dict:
    return {"name": name, "price": price, "point": point, **extra}


def _points(player: str, line: float, **market) -> dict:
    return {
        "key": "player_points",
        "line_type": "main",
        "outcomes": [
            _outcome("Over", -115, line, description=player),
            _outcome("Under", -105, line, description=player),
        ],
        **market,
    }


def _event(event_id: str, start: datetime, books: dict[str, list[dict]], **extra) -> dict:
    return {
        "id": event_id,
        "commence_time": start.isoformat(),
        "away_team": "San Antonio Spurs",
        "home_team": "New York Knicks",
        "bookmakers": [
            {"key": key, "last_update": SEEN, "markets": markets}
            for key, markets in books.items()
        ],
        **extra,
    }


def test_upcoming_events_skips_started_live_and_far_off_games():
    soon = NOW + timedelta(hours=3)
    events = [
        _event("ok", soon, {}),
        _event("started", NOW - timedelta(minutes=1), {}),
        _event("live", soon, {}, live=True, home_team="Miami Heat"),
        _event("next-year", NOW + timedelta(days=365), {}),
    ]
    assert [event["id"] for event in upcoming_events(events, NOW)] == ["ok"]


def test_upcoming_events_keeps_the_copy_with_most_books():
    soon = NOW + timedelta(hours=3)
    events = [
        _event("thin", soon, {"fanduel": []}),
        _event("full", soon + timedelta(minutes=10), {"fanduel": [], "novig": []}),
    ]
    assert [event["id"] for event in upcoming_events(events, NOW)] == ["full"]


def test_props_use_each_books_own_stat_name():
    books = {
        "fanduel": [_points("Jalen Brunson", 27.5)],
        "underdog": [_points("Jalen Brunson", 27.5)],
        "prizepicks": [_points("Jalen Brunson", 27.5)],
    }
    boards = to_boards("nba", [_event("e1", NOW + timedelta(hours=3), books)], now=NOW)
    assert {q.market_raw for q in boards["fanduel"].quotes} == {"points"}
    assert {q.market_raw for q in boards["underdog"].quotes} == {"points"}
    assert {q.market_raw for q in boards["prizepicks"].quotes} == {"Points"}
    assert {q.side for q in boards["prizepicks"].quotes} == {"pick"}
    over = next(q for q in boards["fanduel"].quotes if q.side == "over")
    assert (over.subject_name, float(over.line), over.price_american) == (
        "Jalen Brunson",
        27.5,
        -115,
    )


def test_props_come_only_from_the_players_next_game():
    first = NOW + timedelta(hours=3)
    events = [
        _event("later", first + timedelta(days=2), {"fanduel": [_points("Jalen Brunson", 25.5)]}),
        _event("next", first, {"fanduel": [_points("Jalen Brunson", 27.5)]}),
    ]
    quotes = to_boards("nba", events, now=NOW)["fanduel"].quotes
    assert {q.book_event_id for q in quotes} == {"next"}


@pytest.mark.parametrize(
    "market",
    [
        {"suspended_at": SEEN},
        {"period": "1h"},
        {"line_type": "milestone"},
        {"line_type": "alternate"},
    ],
)
def test_props_that_are_not_open_full_game_mains_are_skipped(market: dict):
    event = _event(
        "e1", NOW + timedelta(hours=3), {"fanduel": [_points("Jalen Brunson", 27.5, **market)]}
    )
    assert to_boards("nba", [event], now=NOW)["fanduel"].quotes == []


def test_game_lines_keep_mains_and_name_the_team():
    spread = {
        "key": "spreads",
        "line_type": "main",
        "outcomes": [
            _outcome("San Antonio Spurs", -110, -3.5, side="away"),
            _outcome("New York Knicks", -110, 3.5, side="home"),
        ],
    }
    alternate = {**spread, "line_type": "alternate"}
    team_total = {
        "key": "totals",
        "line_type": "main",
        "team": "New York Knicks",
        "outcomes": [_outcome("Over", -110, 110.5)],
    }
    event = _event(
        "e1", NOW + timedelta(hours=3), {"pinnacle": [spread, alternate, team_total]}
    )
    quotes = to_boards("nba", [event], now=NOW)["pinnacle"].quotes
    assert [(q.market_raw, q.side, q.team, float(q.line)) for q in quotes] == [
        ("spread", "away", "San Antonio Spurs", -3.5),
        ("spread", "home", "New York Knicks", 3.5),
        ("team_total", "over", "New York Knicks", 110.5),
    ]


def test_board_time_is_when_propline_read_the_book_and_never_the_future():
    event = _event("e1", NOW + timedelta(hours=3), {"fanduel": [], "novig": []})
    event["bookmakers"][1]["last_update"] = (NOW + timedelta(minutes=5)).isoformat()
    boards = to_boards("nba", [event], now=NOW)
    assert boards["fanduel"].scraped_at == datetime(2026, 12, 24, 19, 59, tzinfo=timezone.utc)
    assert boards["novig"].scraped_at == NOW


def test_enabled_leagues_reads_the_setting(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ODDS_PROPLINE_LEAGUES", raising=False)
    assert enabled_leagues() == frozenset()
    monkeypatch.setenv("ODDS_PROPLINE_LEAGUES", " NBA ,")
    assert enabled_leagues() == {"nba"}
    monkeypatch.setenv("ODDS_PROPLINE_LEAGUES", "nba,mlb,wnba,nfl")
    assert enabled_leagues() == {"nba", "mlb", "wnba", "nfl"}
    monkeypatch.setenv("ODDS_PROPLINE_LEAGUES", "nba,cricket")
    with pytest.raises(ValueError, match="cricket"):
        enabled_leagues()


def test_requested_books_include_the_extra_sportsbooks_propline_offers():
    assert {
        "hardrock",
        "fanatics",
        "betmgm",
        "betrivers",
        "thescorebet",
        "fliff",
    } <= set(propline._BOOKS)
    assert "caesars" not in propline._BOOKS


def test_extra_sportsbooks_keep_main_game_lines_and_skip_caesars():
    spread = {
        "key": "spreads",
        "line_type": "main",
        "outcomes": [
            _outcome("San Antonio Spurs", -110, -3.5, side="away"),
            _outcome("New York Knicks", -110, 3.5, side="home"),
        ],
    }
    books = {
        "hardrock": [spread],
        "fanatics": [spread],
        "betmgm": [spread],
        "betrivers": [spread],
        "thescorebet": [spread],
        "fliff": [spread],
        "caesars": [spread],
    }
    boards = to_boards("nba", [_event("e1", NOW + timedelta(hours=3), books)], now=NOW)
    assert set(boards) == {
        "hardrock",
        "fanatics",
        "betmgm",
        "betrivers",
        "thescore",
        "fliff",
    }
    assert {q.book for q in boards["thescore"].quotes} == {"thescore"}
    assert [(q.market_raw, q.side, float(q.line)) for q in boards["hardrock"].quotes] == [
        ("spread", "away", -3.5),
        ("spread", "home", 3.5),
    ]


def test_mlb_hits_use_the_sportsbook_stat_name():
    hits = {
        "key": "batter_hits",
        "line_type": "main",
        "outcomes": [
            _outcome("Over", -115, 1.5, description="Aaron Judge"),
            _outcome("Under", -105, 1.5, description="Aaron Judge"),
        ],
    }
    event = {
        "id": "mlb1",
        "commence_time": (NOW + timedelta(hours=3)).isoformat(),
        "away_team": "Boston Red Sox",
        "home_team": "New York Yankees",
        "bookmakers": [{"key": "fanduel", "last_update": SEEN, "markets": [hits]}],
    }
    quotes = to_boards("mlb", [event], now=NOW)["fanduel"].quotes
    assert {q.market_raw for q in quotes} == {"hits"}
    assert {q.league for q in quotes} == {"mlb"}


def test_run_without_a_key_fails_and_makes_no_request(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("PROPLINE_API_KEY", raising=False)
    monkeypatch.setattr(propline, "fetch", lambda *_: pytest.fail("made a request"))
    assert propline.run("nba", dry_run=True) == 1


def test_run_succeeds_when_the_league_has_no_upcoming_games(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PROPLINE_API_KEY", "test-key")
    monkeypatch.setattr(propline, "fetch", lambda *_: [])
    monkeypatch.setattr(
        "src.odds.ingest.clear_league",
        lambda *_args, **_kwargs: pytest.fail("dry run cleared boards"),
    )
    assert propline.run("mlb", dry_run=True) == 0
    assert propline.run("wnba", dry_run=True) == 0


def test_run_clears_leftover_boards_when_the_league_has_no_upcoming_games(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("PROPLINE_API_KEY", "test-key")
    monkeypatch.setattr(propline, "fetch", lambda *_: [])
    monkeypatch.setattr("src.odds.ingest.ingest_enabled", lambda: True)
    cleared: list[str] = []

    def _clear(league: str, *, scraped_at):
        cleared.append(league)
        return True

    monkeypatch.setattr("src.odds.ingest.clear_league", _clear)
    assert propline.run("wnba") == 0
    assert cleared == ["wnba"]


def test_anytime_touchdowns_are_half_lines_however_the_book_lists_them():
    def touchdown(*outcomes: dict) -> dict:
        return {"key": "player_anytime_td", "line_type": "main", "outcomes": list(outcomes)}

    books = {
        "bovada": [touchdown(_outcome("AJ Dillon (PHI)", 825, description="AJ Dillon (PHI)"))],
        "kalshi": [
            touchdown(
                _outcome("Yes", 1011, description="AJ Dillon"),
                _outcome("No", -1329, description="AJ Dillon"),
            )
        ],
        "novig": [touchdown(_outcome("Over", 900, 0.5, description="AJ Dillon"))],
    }
    boards = to_boards("nfl", [_event("e1", NOW + timedelta(hours=3), books)], now=NOW)
    seen = {
        (book, q.subject_name, q.market_raw, q.side, float(q.line), q.price_american)
        for book, board in boards.items()
        for q in board.quotes
    }
    assert seen == {
        ("bovada", "AJ Dillon", "touchdowns", "over", 0.5, 825),
        ("kalshi", "AJ Dillon", "touchdowns", "over", 0.5, 1011),
        ("kalshi", "AJ Dillon", "touchdowns", "under", 0.5, -1329),
        ("novig", "AJ Dillon", "touchdowns", "over", 0.5, 900),
    }


@pytest.mark.parametrize(
    ("league", "market", "stored"),
    [
        ("nba", "player_points", "points"),
        ("wnba", "player_points", "points"),
        ("nfl", "player_pass_yds", "passing_yards"),
        ("mlb", "batter_hits", "hits"),
    ],
)
def test_bet365_is_requested_and_stores_only_props(league, market, stored, monkeypatch):
    from src.odds.normalize.finalize import finalize_board

    spread = {
        "key": "spreads",
        "line_type": "main",
        "outcomes": [_outcome("New York Knicks", -110, -3.5, side="home")],
    }
    event = _event(
        "e1",
        NOW + timedelta(hours=3),
        {"bet365": [_points("Test Player", 20.5, key=market), spread]},
    )
    requested = {}

    class Response:
        status_code = 200
        headers: dict = {}

        def raise_for_status(self):
            pass

        def json(self):
            return [event]

    def get(url, **kwargs):
        requested.update(kwargs["params"])
        return Response()

    monkeypatch.setattr(propline.requests, "get", get)
    events = propline.fetch(league, "test-key")
    assert "bet365" in requested["bookmakers"].split(",")

    quotes = finalize_board(to_boards(league, events, now=NOW)["bet365"].quotes)
    assert sorted(
        (q.book, q.kind, q.market_raw, q.subject_name, float(q.line), q.side, q.price_american)
        for q in quotes
    ) == [
        ("bet365", "prop", stored, "Test Player", 20.5, "over", -115),
        ("bet365", "prop", stored, "Test Player", 20.5, "under", -105),
    ]
