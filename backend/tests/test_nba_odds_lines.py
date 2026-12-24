"""NBA open and closing team lines, mapped by tricode."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def _price(line, price, scraped_at, *, quote_key="q"):
    return {
        "quote_key": quote_key,
        "line": line,
        "price_american": price,
        "is_main": True,
        "scraped_at": scraped_at,
    }


def _row(**overrides):
    row = {
        "book": "draftkings",
        "book_event_id": "dk-1",
        "market_raw": "spread",
        "subject_name": None,
        "side": "away",
        "home_team": "Milwaukee Bucks",
        "away_team": "Golden State Warriors",
        "open": _price(3.5, -110, "2026-12-24T18:00:00+00:00", quote_key="open"),
        "closing": _price(4.5, -108, "2026-12-24T22:00:00+00:00", quote_key="close"),
        "moves": 1,
    }
    row.update(overrides)
    return row


def _full_book(book="draftkings", event="dk-1"):
    return [
        _row(book=book, book_event_id=event, market_raw="spread", side="away",
             open=_price(3.5, -110, "2026-12-24T18:00:00+00:00"),
             closing=_price(4.5, -108, "2026-12-24T22:00:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="spread", side="home",
             open=_price(-3.5, -110, "2026-12-24T18:00:00+00:00"),
             closing=_price(-4.5, -112, "2026-12-24T22:00:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="total", side="over",
             open=_price(228.5, -110, "2026-12-24T18:00:00+00:00"),
             closing=_price(229.5, -105, "2026-12-24T22:05:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="total", side="under",
             open=_price(228.5, -110, "2026-12-24T18:00:00+00:00"),
             closing=_price(229.5, -115, "2026-12-24T22:05:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="moneyline", side="away",
             open=_price(None, 150, "2026-12-24T18:00:00+00:00"),
             closing=_price(None, 136, "2026-12-24T22:10:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="moneyline", side="home",
             open=_price(None, -170, "2026-12-24T18:00:00+00:00"),
             closing=_price(None, -162, "2026-12-24T22:10:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="team_total", side="over",
             open=_price(114.5, -110, "2026-12-24T18:00:00+00:00"),
             closing=_price(115.5, -110, "2026-12-24T22:00:00+00:00")),
    ]


def test_nba_odds_lines_maps_team_names_to_boards(monkeypatch):
    captured: dict[str, object] = {}

    def fake_closing(league, date, **kwargs):
        captured["league"] = league
        captured["date"] = date
        captured.update(kwargs)
        return _full_book()

    monkeypatch.setattr("app.domains.nba.odds_lines.get_closing_quotes", fake_closing)
    client = TestClient(app)
    response = client.get("/api/nba/odds/lines?date=2026-12-24&away=GSW&home=MIL")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert captured["league"] == "nba"
    assert captured["date"] == "2026-12-24"
    assert captured["kind"] == "game"
    assert captured["upcoming"] is True
    books = response.json()["books"]
    assert len(books) == 1
    board = books[0]
    assert board["sportsbook"] == "draftkings"
    assert board["open"]["away"]["spread"]["line"] == 3.5
    assert board["latest"]["home"]["spread"]["line"] == -4.5
    assert board["latest"]["away"]["total"]["line"] == 229.5
    assert board["latest"]["home"]["moneyline"] == -162
    assert board["latest_at"] == "2026-12-24T22:10:00+00:00"


def test_nba_odds_lines_drops_a_mismatched_spread(monkeypatch):
    rows = _full_book()
    rows[1]["closing"]["line"] = -3.5
    monkeypatch.setattr(
        "app.domains.nba.odds_lines.get_closing_quotes",
        lambda *_, **__: rows,
    )
    client = TestClient(app)
    body = client.get("/api/nba/odds/lines?date=2026-12-24&away=GSW&home=MIL").json()
    latest = body["books"][0]["latest"]
    assert latest["away"]["spread"] is None
    assert latest["home"]["spread"] is None
    assert latest["away"]["total"]["line"] == 229.5


def test_nba_odds_lines_returns_empty_when_the_odds_api_is_down(monkeypatch):
    monkeypatch.setattr(
        "app.domains.nba.odds_lines.get_closing_quotes",
        lambda *_, **__: [],
    )
    client = TestClient(app)
    response = client.get("/api/nba/odds/lines?date=2026-12-24&away=GSW&home=MIL")
    assert response.status_code == 200
    assert response.json() == {"books": []}
    assert response.headers["cache-control"] == "no-store"
