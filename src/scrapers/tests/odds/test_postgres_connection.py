"""Scrapers connect to Postgres and do not fall back to a hosted REST client."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import pytest

from src.utils import db as db_mod


def _clear_db_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "DATABASE_URL",
        "SUPABASE_DB_URL",
        "SUPABASE_URL",
        "SUPABASE_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_DB",
        "POSTGRES_HOST",
        "POSTGRES_PORT",
    ):
        monkeypatch.delenv(name, raising=False)


def test_postgres_url_uses_local_postgres_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_db_env(monkeypatch)
    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://supabase.example/db")
    monkeypatch.setenv("POSTGRES_USER", "hoopvista")
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss/word")
    monkeypatch.setenv("POSTGRES_DB", "hoopvista")
    monkeypatch.setenv("POSTGRES_PORT", "5433")

    url = db_mod.postgres_url()

    assert url == "postgresql://hoopvista:p%40ss%2Fword@127.0.0.1:5433/hoopvista"


def test_database_url_overrides_postgres_parts(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_db_env(monkeypatch)
    monkeypatch.setenv("POSTGRES_USER", "hoopvista")
    monkeypatch.setenv("POSTGRES_PASSWORD", "hoopvista")
    monkeypatch.setenv("POSTGRES_DB", "hoopvista")
    monkeypatch.setenv("DATABASE_URL", "postgresql://tester:secret@127.0.0.1:55432/odds")

    assert db_mod.postgres_url() == "postgresql://tester:secret@127.0.0.1:55432/odds"


def test_upsert_df_does_not_fall_back_when_postgres_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_postgres(*_args, **_kwargs):
        raise RuntimeError("wire down")

    monkeypatch.setattr(db_mod, "_align_df_to_table", lambda df, **_kwargs: df)
    monkeypatch.setattr(db_mod, "_upsert_df_postgres", fail_postgres)
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-role")

    df = pd.DataFrame(
        [
            {
                "league": "mlb",
                "event_id": 1,
                "market_type": "moneyline",
                "side": "home",
                "points": None,
                "scraped_at": datetime(2026, 8, 10, tzinfo=timezone.utc),
            }
        ]
    )

    with pytest.raises(RuntimeError, match="wire down"):
        db_mod.upsert_df(
            "mlb_prophetx_team",
            df,
            schema="odds",
            conflict_cols=["league", "event_id", "market_type", "side", "points", "scraped_at"],
            lineage_col=None,
        )
