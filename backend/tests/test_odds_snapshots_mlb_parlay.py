from __future__ import annotations

from datetime import datetime, timezone
from app.core import odds_snapshots as svc
from app.domains.mlb import props as mlb_props
from app.domains.mlb.prop_fair import american_to_fair_pct


def test_fetch_latest_parlay_api_odds_mlb(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: calls.append(league) or [],
    )
    assert svc.fetch_latest_parlay_api_odds("mlb") == []
    assert calls == ["mlb"]


def test_fetch_latest_parlay_api_odds_defaults_to_mlb(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: calls.append(league) or [],
    )
    assert svc.fetch_latest_parlay_api_odds() == []
    assert calls == ["mlb"]


def test_fetch_latest_parlay_api_odds_wnba(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: calls.append(league) or [],
    )
    assert svc.fetch_latest_parlay_api_odds(" WNBA ") == []
    assert calls == ["wnba"]


def test_index_parlay_api_odds_by_book_builds_side_keys():
    scraped_at = datetime(2026, 8, 19, 16, 0, tzinfo=timezone.utc)
    rows = [
        {
            "sportsbook": "draftkings",
            "player_name": "Aaron Judge",
            "market_type": "batter_home_runs",
            "side": "over",
            "line_score": 0.5,
            "american_price": -130,
            "scraped_at": scraped_at,
        },
        {
            "sportsbook": "kalshi",
            "player_name": "Aaron Judge",
            "market_type": "batter_home_runs",
            "side": "under",
            "line_score": 0.5,
            "american_price": 110,
            "scraped_at": scraped_at.isoformat(),
        },
    ]
    assert hasattr(mlb_props, "index_parlay_api_odds_by_book")
    indexes = mlb_props.index_parlay_api_odds_by_book(rows)
    assert "draftkings" in indexes
    assert "kalshi" in indexes

    dk_key = ("aaron judge", "home_runs", "over", 0.5)
    kalshi_key = ("aaron judge", "home_runs", "under", 0.5)
    assert dk_key in indexes["draftkings"]
    assert kalshi_key in indexes["kalshi"]

    dk_hit = indexes["draftkings"][dk_key]
    assert dk_hit["american"] == -130
    assert dk_hit["fair_pct"] == american_to_fair_pct(-130)
    assert dk_hit["changed_at"] == scraped_at

    kalshi_hit = indexes["kalshi"][kalshi_key]
    assert kalshi_hit["american"] == 110
    assert kalshi_hit["fair_pct"] == american_to_fair_pct(110)
    assert kalshi_hit["changed_at"] == scraped_at


def test_index_parlay_api_odds_by_book_skips_unknown_markets():
    rows = [
        {
            "sportsbook": "fanduel",
            "player_name": "Aaron Judge",
            "market_type": "player_first_touchdown",
            "side": "over",
            "line_score": 0.5,
            "american_price": -110,
            "scraped_at": "2026-08-19T16:00:00+00:00",
        }
    ]
    assert hasattr(mlb_props, "index_parlay_api_odds_by_book")
    assert mlb_props.index_parlay_api_odds_by_book(rows) == {}
