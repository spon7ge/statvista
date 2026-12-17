from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from app.core import odds_snapshots as svc
from src.odds import load_snapshots


@pytest.mark.parametrize(
    "fetcher",
    [svc.fetch_latest_prizepicks, svc.fetch_latest_underdog, svc.fetch_latest_pinnacle],
)
def test_mlb_prop_fetchers_read_the_odds_api(fetcher, monkeypatch):
    calls: list[tuple[str, str]] = []

    def fake(league: str, kind: str) -> list[dict]:
        calls.append((league, kind))
        return []

    monkeypatch.setattr("app.core.odds_api.get_quotes", fake)
    assert fetcher(" MLB ") == []
    assert calls == [("mlb", "prop")]


def test_fetch_latest_prophetx_reads_mlb_props(monkeypatch):
    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: calls.append((league, kind)) or [],
    )
    assert svc.fetch_latest_prophetx() == []
    assert calls == [("mlb", "prop")]


def test_fetch_latest_novig_reads_mlb_props(monkeypatch):
    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "app.core.odds_api.get_quotes",
        lambda league, kind: calls.append((league, kind)) or [],
    )
    assert svc.fetch_latest_novig() == []
    assert calls == [("mlb", "prop")]


@pytest.mark.parametrize("fetcher", [svc.fetch_latest_prophetx, svc.fetch_latest_novig])
def test_fetch_latest_px_novig_mains_only_drops_alts(fetcher, monkeypatch):
    quote = {
        "book": "prophetx" if fetcher is svc.fetch_latest_prophetx else "novig",
        "subject_name": "Mike Trout",
        "market_raw": "hits",
        "side": "over",
        "line": 1.5,
        "price_american": -110,
        "is_main": False,
        "book_event_id": "e1",
        "scraped_at": "2026-06-01T18:00:00+00:00",
        "changed_at": "2026-06-01T18:00:00+00:00",
    }
    monkeypatch.setattr("app.core.odds_api.get_quotes", lambda league, kind: [quote])
    from app.core.odds_api import clear_memo

    clear_memo()
    assert fetcher("mlb", mains_only=True) == []


def test_load_pinnacle_props_snapshot_routes_mlb_to_mlb_table(monkeypatch):
    monkeypatch.setenv("ODDS_WRITE_DB", "1")
    scraped_at = datetime(2026, 8, 5, tzinfo=timezone.utc)
    rows = [
        {
            "league": "mlb",
            "player_name": "Shohei Ohtani",
            "market_type": "player_total_bases",
            "stat_category": "hitting",
            "side": "over",
            "line_score": 1.5,
            "american_price": -110,
            "scraped_at": scraped_at,
            "fetched_at": scraped_at,
        }
    ]

    with (
        patch.object(
            load_snapshots,
            "selenium_pinnacle_props_to_rows",
            return_value=rows,
        ),
        patch.object(
            load_snapshots,
            "apply_change_filter",
            side_effect=lambda table, df, league: df,
        ),
        patch.object(load_snapshots, "upsert_df") as upsert_df,
    ):
        count = load_snapshots.load_pinnacle_props_snapshot(
            [{}],
            league=" MLB ",
            scraped_at=scraped_at,
        )

    assert count == 1
    assert upsert_df.call_args.args[0] == "mlb_pinnacle"
