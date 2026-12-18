from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.domains.nba.schemas_prop_board import NbaPropBoardResponse
from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


def test_tennis_props_board_200_is_uncached(client):
    sample = NbaPropBoardResponse(
        as_of=datetime(2026, 12, 17, tzinfo=timezone.utc),
        warnings=[],
        rows=[],
    )
    with patch(
        "app.domains.tennis.routes.get_tennis_prop_board",
        new=AsyncMock(return_value=sample),
    ):
        res = client.get("/api/tennis/props/board")

    assert res.status_code == 200
    body = res.json()
    assert body["rows"] == []
    assert body["warnings"] == []
    assert "as_of" in body
    assert res.headers["cache-control"] == "no-store"


def test_tennis_props_board_unknown_book_is_422(client):
    res = client.get("/api/tennis/props/board?book=betmgm")
    assert res.status_code == 422
    assert res.json()["detail"] == "unknown book: betmgm"
    assert res.headers["cache-control"] == "no-store"
