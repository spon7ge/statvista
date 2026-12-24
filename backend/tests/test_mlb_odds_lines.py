"""MLB open and closing team lines, mapped by tricode."""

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
        "market_raw": "run_line",
        "subject_name": None,
        "side": "away",
        "home_team": "Atlanta Braves",
        "away_team": "Philadelphia Phillies",
        "open": _price(1.5, -110, "2026-10-01T18:00:00+00:00", quote_key="open"),
        "closing": _price(1.5, -108, "2026-10-01T22:00:00+00:00", quote_key="close"),
        "moves": 1,
    }
    row.update(overrides)
    return row


def _full_book(book="draftkings", event="dk-1"):
    return [
        _row(book=book, book_event_id=event, market_raw="run_line", side="away",
             open=_price(1.5, -110, "2026-10-01T18:00:00+00:00"),
             closing=_price(1.5, -108, "2026-10-01T22:00:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="run_line", side="home",
             open=_price(-1.5, -110, "2026-10-01T18:00:00+00:00"),
             closing=_price(-1.5, -112, "2026-10-01T22:00:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="total_runs", side="over",
             open=_price(7.5, -110, "2026-10-01T18:00:00+00:00"),
             closing=_price(8.5, -105, "2026-10-01T22:05:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="total_runs", side="under",
             open=_price(7.5, -110, "2026-10-01T18:00:00+00:00"),
             closing=_price(8.5, -115, "2026-10-01T22:05:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="moneyline", side="away",
             open=_price(None, 150, "2026-10-01T18:00:00+00:00"),
             closing=_price(None, 136, "2026-10-01T22:10:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="moneyline", side="home",
             open=_price(None, -170, "2026-10-01T18:00:00+00:00"),
             closing=_price(None, -162, "2026-10-01T22:10:00+00:00")),
        _row(book=book, book_event_id=event, market_raw="team_total", side="over",
             open=_price(3.5, -110, "2026-10-01T18:00:00+00:00"),
             closing=_price(4.5, -110, "2026-10-01T22:00:00+00:00")),
    ]


def test_mlb_odds_lines_maps_run_line_and_total_runs(monkeypatch):
    captured: dict[str, object] = {}

    def fake_closing(league, date, **kwargs):
        captured["league"] = league
        captured["date"] = date
        captured.update(kwargs)
        return _full_book()

    monkeypatch.setattr("app.domains.mlb.odds_lines.get_closing_quotes", fake_closing)
    client = TestClient(app)
    response = client.get("/api/mlb/odds/lines?date=2026-10-01&away=PHI&home=ATL")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert captured["league"] == "mlb"
    assert captured["date"] == "2026-10-01"
    assert captured["kind"] == "game"
    assert captured["upcoming"] is True
    books = response.json()["books"]
    assert len(books) == 1
    board = books[0]
    assert board["sportsbook"] == "draftkings"
    assert board["open"]["away"]["spread"]["line"] == 1.5
    assert board["latest"]["home"]["spread"]["line"] == -1.5
    assert board["latest"]["away"]["total"]["line"] == 8.5
    assert board["latest"]["home"]["moneyline"] == -162
    assert board["latest_at"] == "2026-10-01T22:10:00+00:00"


def test_mlb_odds_lines_drops_a_mismatched_run_line(monkeypatch):
    rows = _full_book()
    rows[1]["closing"]["line"] = -2.5
    monkeypatch.setattr(
        "app.domains.mlb.odds_lines.get_closing_quotes",
        lambda *_, **__: rows,
    )
    client = TestClient(app)
    body = client.get("/api/mlb/odds/lines?date=2026-10-01&away=PHI&home=ATL").json()
    latest = body["books"][0]["latest"]
    assert latest["away"]["spread"] is None
    assert latest["home"]["spread"] is None
    assert latest["away"]["total"]["line"] == 8.5


def test_mlb_odds_lines_returns_empty_when_the_odds_api_is_down(monkeypatch):
    monkeypatch.setattr(
        "app.domains.mlb.odds_lines.get_closing_quotes",
        lambda *_, **__: [],
    )
    client = TestClient(app)
    response = client.get("/api/mlb/odds/lines?date=2026-10-01&away=PHI&home=ATL")
    assert response.status_code == 200
    assert response.json() == {"books": []}
    assert response.headers["cache-control"] == "no-store"
