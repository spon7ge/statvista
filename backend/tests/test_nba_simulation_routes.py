"""HTTP modes and simulation routes."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_setup_and_run_routes_exist() -> None:
    paths = app.openapi()["paths"]
    assert "/api/nba/simulations/{espn_event_id}/setup" in paths
    assert "/api/nba/simulations/{espn_event_id}" in paths
    assert "/api/nba/simulations/runs/{run_id}/bets" in paths
    assert "/api/nba/simulations/runs/{run_id}/games/{n}" in paths


def test_run_returns_503_when_engine_is_off(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.domains.nba.simulation.service.SIMULATION_ENGINE", "off"
    )
    response = client.post(
        "/api/nba/simulations/401810001",
        json={"minutes": {}, "score": None},
    )
    assert response.status_code == 503


def test_started_game_setup_returns_409(monkeypatch) -> None:
    from app.domains.nba.simulation.service import SimulationError

    async def started(_event_id):
        raise SimulationError("Game has started", status_code=409)

    monkeypatch.setattr("app.domains.nba.routes.load_setup_payload", started)
    response = client.get("/api/nba/simulations/401810001/setup")
    assert response.status_code == 409


def test_expired_run_returns_404(monkeypatch) -> None:
    from app.domains.nba.simulation.service import SimulationError

    def missing(_run_id):
        raise SimulationError("run not found", status_code=404)

    monkeypatch.setattr("app.domains.nba.routes.get_run", missing)
    response = client.get("/api/nba/simulations/runs/missing/bets?book=draftkings")
    assert response.status_code == 404


def test_tomorrow_game_without_props_still_returns_game_lines(monkeypatch) -> None:
    from app.domains.nba.simulation.engine import GameSetup, SimulationRuns
    import numpy as np

    setup = GameSetup(
        event_id="401810099",
        away_abbrev="NYK",
        home_abbrev="BOS",
        players=(),
        score_target=None,
    )
    stored = {
        "setup": setup,
        "engine": type("E", (), {"stats": ("points", "rebounds", "assists", "threes")})(),
        "result": SimulationRuns(
            team_score=np.array([[100, 110], [98, 120]], dtype=np.int16),
            player_stats=np.zeros((2, 0, 4), dtype=np.int16),
            player_keys=(),
            stats=("points", "rebounds", "assists", "threes"),
        ),
        "summary": {"setup": {"minutes": {}}},
    }

    async def fake_setup(_event_id):
        return {
            "espn_event_id": "401810099",
            "_odds": {"as_of": "2026-12-25T00:00:00Z", "by_book": {}},
            "_away_rows": [],
            "_home_rows": [],
        }

    async def fake_quotes(payload, book, score_targeted=False):
        return {
            "quotes": [
                {
                    "kind": "total",
                    "side": "over",
                    "line": 200.5,
                    "american": -110,
                    "book": book,
                }
            ],
            "books_same_line": {},
            "stale_books": set(),
            "stale": False,
            "props_unavailable": True,
            "odds_as_of": "2026-12-25T00:00:00Z",
        }

    monkeypatch.setattr("app.domains.nba.routes.get_run", lambda _run_id: stored)
    monkeypatch.setattr("app.domains.nba.routes.load_setup_payload", fake_setup)
    monkeypatch.setattr("app.domains.nba.routes.quotes_for_book", fake_quotes)
    response = client.get("/api/nba/simulations/runs/abc/bets?book=draftkings")
    assert response.status_code == 200
    body = response.json()
    assert body["props_unavailable"] is True
    assert body["props_message"] == "Player props for this game aren't available yet."
    assert any(row["kind"] == "total" for row in body["bets"])
