"""Odds API process. It does not call books or any other odds service."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware

from src.odds_api.routes import ApiError, error_body, router
from src.odds_api.settings import Settings, load_settings
from src.odds_api.store_pg import PgStore
from src.odds_api.store_redis import RedisStore

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    loaded = settings or load_settings()
    if not loaded.token:
        logger.warning("ODDS_API_TOKEN is unset; odds API auth is off")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        app.state.redis_store.close()
        app.state.pg_store.close()

    app = FastAPI(lifespan=lifespan)
    app.add_middleware(GZipMiddleware, minimum_size=2048)
    app.state.settings = loaded
    app.state.clock = lambda: datetime.now(timezone.utc)
    app.state.redis_store = RedisStore(loaded.redis_url, loaded.redis_prefix)
    app.state.pg_store = PgStore(loaded.database_url)
    app.add_exception_handler(ApiError, _handle_api_error)
    app.include_router(router)
    return app


async def _handle_api_error(_request, exc: ApiError):
    return error_body(exc)


app = create_app()
