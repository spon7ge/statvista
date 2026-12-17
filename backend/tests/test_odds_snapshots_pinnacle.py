from app.core import odds_snapshots as svc
from app.core.odds_api import clear_memo


def test_pinnacle_sql_targets_wnba_pinnacle_table():
    assert "odds.wnba_pinnacle" in svc._PINNACLE_SQL
    assert "market_type" in svc._PINNACLE_SQL
    assert "american_price" in svc._PINNACLE_SQL


def _team(**overrides):
    row = {
        "book": "pinnacle",
        "kind": "game",
        "market_raw": "spread",
        "side": "away",
        "line": -4.5,
        "price_american": -110,
        "is_main": True,
        "period": "0",
        "subject_name": "Las Vegas Aces",
        "team": "Las Vegas Aces",
        "home_team": "New York Liberty",
        "away_team": "Las Vegas Aces",
        "book_event_id": "12345",
        "start_time": "2026-08-03T19:00:00+00:00",
        "scraped_at": "2026-06-01T18:00:00+00:00",
        "changed_at": "2026-06-01T18:00:00+00:00",
    }
    row.update(overrides)
    return row


def test_pinnacle_team_drops_alternates_and_other_periods(monkeypatch):
    clear_memo()
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: [
            _team(),
            _team(is_main=False, book_event_id="alt"),
            _team(period="1", market_raw="spread", book_event_id="q1"),
        ],
    )
    out = svc.fetch_latest_pinnacle_team("wnba")
    assert len(out) == 1
    assert out[0]["period"] == 0
    assert out[0]["is_alternate"] is False
    assert out[0]["matchup_id"] == "12345"


def test_fetch_latest_pinnacle_team_mlb_asks_for_mlb(monkeypatch):
    clear_memo()
    seen: list[str] = []
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: seen.append(league) or [],
    )
    assert svc.fetch_latest_pinnacle_team("mlb") == []
    assert seen == ["mlb"]


def test_fetch_latest_pinnacle_returns_rows(monkeypatch):
    clear_memo()
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: [
            {
                "book": "pinnacle",
                "subject_name": "A'ja Wilson",
                "market_raw": "player_points",
                "side": "over",
                "line": 22.5,
                "price_american": -115,
                "is_main": True,
                "scraped_at": "2026-06-01T18:00:00+00:00",
                "changed_at": "2026-06-01T18:00:00+00:00",
            }
        ],
    )
    out = svc.fetch_latest_pinnacle("wnba")
    assert out[0]["player_name"] == "A'ja Wilson"
    assert out[0]["american_price"] == -115


def test_fetch_latest_pinnacle_empty_when_the_api_is_down(monkeypatch):
    clear_memo()
    monkeypatch.setattr("app.core.odds_api.get_quotes", lambda league, kind: [])
    assert svc.fetch_latest_pinnacle() == []


def test_fetch_latest_pinnacle_team_empty_when_the_api_is_down(monkeypatch):
    clear_memo()
    monkeypatch.setattr("app.core.odds_api.get_quotes", lambda league, kind: [])
    assert svc.fetch_latest_pinnacle_team() == []


def test_fetch_latest_prophetx_team_keeps_full_game_markets(monkeypatch):
    clear_memo()
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: [
            _team(book="prophetx", market_raw="moneyline", line=None, side="home"),
            _team(book="prophetx", market_raw="1st_inning", book_event_id="inn"),
        ],
    )
    out = svc.fetch_latest_prophetx_team("mlb")
    assert [row["market_type"] for row in out] == ["moneyline"]


def test_fetch_latest_prophetx_team_wnba_asks_for_wnba(monkeypatch):
    clear_memo()
    seen: list[str] = []
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: seen.append(league) or [],
    )
    assert svc.fetch_latest_prophetx_team("wnba") == []
    assert seen == ["wnba"]


def test_fetch_latest_novig_team_keeps_full_game_markets(monkeypatch):
    clear_memo()
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: [
            _team(book="novig", market_raw="run_line", side="away"),
            _team(book="novig", market_raw="1st_inning", book_event_id="inn"),
        ],
    )
    out = svc.fetch_latest_novig_team("mlb")
    assert [row["market_type"] for row in out] == ["run_line"]
