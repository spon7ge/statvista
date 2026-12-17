from app.core import odds_snapshots as svc
from app.core.odds_api import clear_memo


def _quote(**overrides):
    row = {
        "book": "prizepicks",
        "subject_name": "A'ja Wilson",
        "market_raw": "Points",
        "side": "pick",
        "variant": "standard",
        "line": 22.5,
        "is_main": True,
        "scraped_at": "2026-06-01T18:00:00+00:00",
        "changed_at": "2026-06-01T18:00:00+00:00",
    }
    row.update(overrides)
    return row


def test_fetch_latest_prizepicks_returns_rows(monkeypatch):
    clear_memo()
    monkeypatch.setattr("app.core.odds_api.get_quotes", lambda league, kind: [_quote()])
    out = svc.fetch_latest_prizepicks("wnba")
    assert out[0]["player_name"] == "A'ja Wilson"
    assert out[0]["stat_type"] == "Points"
    assert out[0]["line_score"] == 22.5
    assert out[0]["odds_type"] == "standard"


def test_fetch_latest_underdog_returns_rows(monkeypatch):
    clear_memo()
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: [
            _quote(
                book="underdog",
                side="over",
                market_raw="Rebounds",
                line=8.5,
                price_american=-112,
                payout_multiplier=1.0,
            )
        ],
    )
    out = svc.fetch_latest_underdog("wnba")
    assert out[0]["player_name"] == "A'ja Wilson"
    assert out[0]["stat_name"] == "Rebounds"
    assert out[0]["american_price"] == -112


def test_fetch_latest_prizepicks_empty_when_the_api_is_down(monkeypatch):
    clear_memo()
    monkeypatch.setattr("app.core.odds_api.get_quotes", lambda league, kind: [])
    assert svc.fetch_latest_prizepicks() == []


def test_fetch_latest_underdog_empty_when_the_api_is_down(monkeypatch):
    clear_memo()
    monkeypatch.setattr("app.core.odds_api.get_quotes", lambda league, kind: [])
    assert svc.fetch_latest_underdog() == []
