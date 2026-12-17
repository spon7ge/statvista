from __future__ import annotations

from unittest.mock import patch

import pytest

from app.core import odds_snapshots as svc


@pytest.mark.parametrize(
    ("fetcher", "table"),
    [
        (svc.fetch_latest_prophetx, "mlb_prophetx"),
        (svc.fetch_latest_novig, "mlb_novig"),
    ],
)
def test_fetch_latest_px_novig_happy_path_includes_stake(fetcher, table, monkeypatch):
    del table
    book = "prophetx" if fetcher is svc.fetch_latest_prophetx else "novig"
    quote = {
        "book": book,
        "subject_name": "Mike Trout",
        "market_raw": "hits",
        "side": "over",
        "line": 1.5,
        "price_american": -110,
        "stake": 25,
        "is_main": True,
        "book_event_id": "e1",
        "scraped_at": "2026-06-01T18:00:00+00:00",
        "changed_at": "2026-06-01T18:00:00+00:00",
    }
    monkeypatch.setattr("app.core.odds_api.get_quotes", lambda league, kind: [quote])
    from app.core.odds_api import clear_memo

    clear_memo()
    rows = fetcher("mlb")
    assert rows[0]["stake"] == 25.0
    assert set(rows[0]) >= {
        "player_name",
        "stat_name",
        "line_score",
        "side",
        "american_price",
        "stake",
        "scraped_at",
    }


@pytest.mark.parametrize(
    ("fetcher", "table"),
    [
        (svc.fetch_latest_prophetx, "mlb_prophetx"),
        (svc.fetch_latest_novig, "mlb_novig"),
    ],
)
def test_fetch_player_prop_snapshot_mains_only_drops_is_main_filter_when_column_missing(
    fetcher, table
):
    del fetcher
    is_main_exc = Exception('column "is_main" does not exist')
    rows = [{"player_name": "Mike Trout", "line_score": 1.5}]

    with patch.object(svc, "_fetch_rows") as fetch_rows:
        fetch_rows.side_effect = [is_main_exc, rows]
        out = svc._fetch_player_prop_snapshot(table, "mlb", mains_only=True)

    assert out == rows
    assert fetch_rows.call_count == 2
    first_sql = fetch_rows.call_args_list[0].args[0]
    second_sql = fetch_rows.call_args_list[1].args[0]
    assert "AND is_main = true" in first_sql
    assert "AND is_main = true" not in second_sql
    assert f"FROM odds.{table}" in second_sql


def test_fetch_player_prop_snapshot_retries_without_stake_when_undefined():
    stake_exc = Exception('column "stake" does not exist')
    rows = [{"player_name": "Mike Trout", "stake": None}]

    with patch.object(svc, "_fetch_rows") as fetch_rows:
        fetch_rows.side_effect = [stake_exc, rows]
        out = svc._fetch_player_prop_snapshot("mlb_prophetx", "mlb")

    assert out == rows
    assert fetch_rows.call_count == 2
    first_sql = fetch_rows.call_args_list[0].args[0]
    second_sql = fetch_rows.call_args_list[1].args[0]
    assert "stake" in first_sql
    assert "stake" not in second_sql
    assert "is_main" in first_sql
    assert "is_main" in second_sql
