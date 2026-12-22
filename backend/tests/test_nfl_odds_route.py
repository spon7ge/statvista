from __future__ import annotations

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.odds import WnbaOddsResponse

client = TestClient(app)


def test_nfl_odds_today_200_shape() -> None:
    sample = WnbaOddsResponse(
        as_of="2026-12-22T12:00:00Z",
        games=[],
        book_boards=[],
    )
    with patch(
        "app.domains.nfl.routes.get_today_odds",
        new=AsyncMock(return_value=sample),
    ):
        res = client.get("/api/nfl/odds/today")

    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-store"
    body = res.json()
    assert "as_of" in body
    assert "games" in body
    assert "book_boards" in body
