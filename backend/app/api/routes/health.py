"""GET /api/health — liveness + DB connectivity."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from app.core import db

router = APIRouter(tags=["health"])


def _degraded(detail: str) -> JSONResponse:
    # curl -f treats any 2xx as success. A down database has to be 503 so the
    # compose healthcheck fails and the site is not marked ready.
    return JSONResponse(
        status_code=503,
        content={"status": "degraded", "db": detail},
    )


@router.get("/health")
def health() -> JSONResponse:
    """Basic health check with a lightweight DB ping."""
    try:
        row = db.query_one("SELECT current_database() AS db_name")
        if row is None:
            return _degraded("empty response")
        return JSONResponse(
            content={
                "status": "ok",
                "db": "connected",
                "database": row["db_name"],
            }
        )
    except HTTPException as exc:
        return _degraded(str(exc.detail))
