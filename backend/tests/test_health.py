"""GET /api/health must fail the HTTP check when Postgres is down.

Compose curls this path with curl -f. A 200 with status=degraded keeps the
api container healthy while the site cannot read the database.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.api.routes import health as health_route


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(health_route.router, prefix="/api")
    return TestClient(app)


def test_health_returns_503_when_postgres_is_down(monkeypatch) -> None:
    def boom(_sql: str):
        raise HTTPException(status_code=503, detail="DB connection error: down")

    monkeypatch.setattr(health_route.db, "query_one", boom)
    response = _client().get("/api/health")
    assert response.status_code == 503
    assert response.json()["status"] == "degraded"


def test_health_returns_503_when_postgres_returns_no_row(monkeypatch) -> None:
    monkeypatch.setattr(health_route.db, "query_one", lambda _sql: None)
    response = _client().get("/api/health")
    assert response.status_code == 503
    assert response.json()["status"] == "degraded"


def test_health_returns_200_when_postgres_answers(monkeypatch) -> None:
    monkeypatch.setattr(
        health_route.db,
        "query_one",
        lambda _sql: {"db_name": "statvista"},
    )
    response = _client().get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "db": "connected",
        "database": "statvista",
    }
