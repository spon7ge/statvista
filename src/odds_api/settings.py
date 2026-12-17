"""Environment for the odds API. Missing token means auth is off."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


@dataclass(frozen=True, slots=True)
class Settings:
    token: str | None
    redis_url: str | None
    redis_prefix: str
    stale_after_seconds: int
    database_url: str | None


def load_settings(env_file: Path | None = None) -> Settings:
    # Compose injects the variables. A host uvicorn process does not, so read
    # the repo .env without overriding anything already set in the environment.
    load_dotenv(env_file or _ENV_FILE, override=False)
    token = (os.environ.get("ODDS_API_TOKEN") or "").strip() or None
    redis_url = (os.environ.get("REDIS_URL") or "").strip() or None
    database_url = (os.environ.get("SUPABASE_DB_URL") or "").strip() or None
    prefix = os.environ.get("ODDS_REDIS_PREFIX", "odds:v1:") or "odds:v1:"
    raw_stale = os.environ.get("ODDS_STALE_AFTER_SECONDS", "900")
    try:
        stale_after = int(raw_stale)
    except ValueError as exc:
        raise RuntimeError(
            f"ODDS_STALE_AFTER_SECONDS must be an integer, got {raw_stale!r}"
        ) from exc
    if stale_after < 1:
        raise RuntimeError("ODDS_STALE_AFTER_SECONDS must be >= 1")
    return Settings(
        token=token,
        redis_url=redis_url,
        redis_prefix=prefix,
        stale_after_seconds=stale_after,
        database_url=database_url,
    )
