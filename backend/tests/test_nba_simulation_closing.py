from app.domains.nba.simulation.closing import closing_market


def test_closing_market_prefers_draftkings_then_fanduel_then_pinnacle(monkeypatch) -> None:
    rows = [
        {
            "book": "pinnacle",
            "market_raw": "spread",
            "side": "home",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "Boston Celtics",
            "closing": {"line": -3.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "pinnacle",
            "market_raw": "spread",
            "side": "away",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "New York Knicks",
            "closing": {"line": 3.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "pinnacle",
            "market_raw": "total",
            "side": "over",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": None,
            "closing": {"line": 220.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "pinnacle",
            "market_raw": "total",
            "side": "under",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": None,
            "closing": {"line": 220.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "draftkings",
            "market_raw": "spread",
            "side": "home",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "Boston Celtics",
            "closing": {"line": -4.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "draftkings",
            "market_raw": "spread",
            "side": "away",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "New York Knicks",
            "closing": {"line": 4.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "draftkings",
            "market_raw": "total",
            "side": "over",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": None,
            "closing": {"line": 221.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "draftkings",
            "market_raw": "total",
            "side": "under",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": None,
            "closing": {"line": 221.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
    ]
    monkeypatch.setattr(
        "app.domains.nba.simulation.closing.get_closing_quotes",
        lambda *args, **kwargs: rows,
    )
    packed = closing_market("2026-12-26", "NYK", "BOS")
    assert packed == {"margin": 4.5, "total": 221.5}


def test_missing_close_stays_blank(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.domains.nba.simulation.closing.get_closing_quotes",
        lambda *args, **kwargs: [],
    )
    assert closing_market("2026-12-26", "NYK", "BOS") == {"margin": None, "total": None}


def test_partial_draftkings_spread_is_kept_when_later_book_is_complete(monkeypatch) -> None:
    rows = [
        {
            "book": "draftkings",
            "market_raw": "spread",
            "side": "home",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "Boston Celtics",
            "closing": {"line": -4.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "draftkings",
            "market_raw": "spread",
            "side": "away",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "New York Knicks",
            "closing": {"line": 4.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "fanduel",
            "market_raw": "spread",
            "side": "home",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "Boston Celtics",
            "closing": {"line": -3.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "fanduel",
            "market_raw": "spread",
            "side": "away",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": "New York Knicks",
            "closing": {"line": 3.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "fanduel",
            "market_raw": "total",
            "side": "over",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": None,
            "closing": {"line": 221.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
        {
            "book": "fanduel",
            "market_raw": "total",
            "side": "under",
            "home_team": "Boston Celtics",
            "away_team": "New York Knicks",
            "subject_name": None,
            "closing": {"line": 221.5, "price_american": -110, "scraped_at": "2026-12-26T23:00:00Z"},
        },
    ]
    monkeypatch.setattr(
        "app.domains.nba.simulation.closing.get_closing_quotes",
        lambda *args, **kwargs: rows,
    )
    packed = closing_market("2026-12-26", "NYK", "BOS")
    assert packed == {"margin": 4.5, "total": 221.5}


def test_closing_market_requests_finished_game_quotes(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_closing(league, date, **kwargs):
        captured["league"] = league
        captured["date"] = date
        captured["kwargs"] = kwargs
        return []

    monkeypatch.setattr(
        "app.domains.nba.simulation.closing.get_closing_quotes",
        fake_closing,
    )
    closing_market("2026-12-26", "NYK", "BOS")
    assert captured["league"] == "nba"
    assert captured["date"] == "2026-12-26"
    assert captured["kwargs"].get("kind") == "game"
    assert captured["kwargs"].get("upcoming") is not True
