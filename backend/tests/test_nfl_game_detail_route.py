import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.domains.nfl.game_detail import clear_game_detail_cache
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
client = TestClient(app)


def setup_function() -> None:
    clear_game_detail_cache()


def test_nfl_game_detail_200() -> None:
    payload = json.loads((FIXTURES / "espn_nfl_summary.json").read_text())
    with patch(
        "app.domains.nfl.game_detail.fetch_espn_summary",
        new=AsyncMock(return_value=payload),
    ):
        res = client.get("/api/nfl/games/401873139")
    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-store"
    body = res.json()
    assert body["league"] == "nfl"
    assert body["away"]["abbrev"] == "NE"
    assert body["home"]["abbrev"] == "KC"
    assert body["status_label"] == "Q3 7:40"


def test_nfl_game_detail_404_invalid_id() -> None:
    res = client.get("/api/nfl/games/abc")
    assert res.status_code == 404
    assert res.json()["detail"] == "Game not found"


def test_nfl_game_detail_404_unknown_event() -> None:
    with patch(
        "app.domains.nfl.game_detail.fetch_espn_summary",
        new=AsyncMock(return_value={"header": {}}),
    ):
        res = client.get("/api/nfl/games/401873139")
    assert res.status_code == 404
    assert res.json()["detail"] == "Game not found"


def test_nfl_game_detail_502() -> None:
    with patch(
        "app.domains.nfl.game_detail.fetch_espn_summary",
        new=AsyncMock(side_effect=RuntimeError("espn down")),
    ):
        res = client.get("/api/nfl/games/401873139")
    assert res.status_code == 502
    assert res.headers["cache-control"] == "no-store"
    assert res.json()["detail"] == "NFL game is temporarily unavailable"
