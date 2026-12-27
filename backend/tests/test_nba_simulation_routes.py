"""HTTP modes and simulation routes."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _custom_features_on(monkeypatch) -> None:
    monkeypatch.setattr("app.domains.nba.routes.SIMULATION_CUSTOM_RUNS", True)
    monkeypatch.setattr("app.domains.nba.routes.SIMULATION_GAME_BETS", True)
    monkeypatch.setattr("app.domains.nba.simulation.assemble.SIMULATION_GAME_BETS", True)
    monkeypatch.setattr("app.domains.nba.simulation.service.SIMULATION_CUSTOM_RUNS", True)
    monkeypatch.setattr("app.domains.nba.simulation.service.SIMULATION_GAME_BETS", True)
    monkeypatch.setattr(
        "app.domains.nba.routes.listed_event_ids", lambda: {"401810001", "401810099"}
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.service.visitor_engine_info",
        lambda: {
            "mode": "placeholder",
            "is_placeholder": True,
            "supports_score_target": True,
            "uses_market_lines": False,
            "runs": 10000,
            "data_date": None,
            "data_stale": False,
            "custom_runs": True,
            "game_bets": True,
        },
    )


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


def test_run_returns_503_when_nba_v1_service_is_down(monkeypatch) -> None:
    from app.domains.nba.simulation.engine import GameSetup, PlayerSetup

    monkeypatch.setattr(
        "app.domains.nba.simulation.service.SIMULATION_ENGINE", "nba_v1"
    )
    monkeypatch.setenv("SIMULATION_ENGINE_URL", "http://127.0.0.1:1")

    setup = GameSetup(
        event_id="401810001",
        away_abbrev="NYK",
        home_abbrev="BOS",
        players=(
            PlayerSetup(
                key="away-1",
                name="Away",
                position="G",
                starter=True,
                minutes=24.0,
                team="away",
                season_minutes=24.0,
                season={"points": 10.0, "rebounds": 4.0, "assists": 3.0, "threes": 1.0},
            ),
            PlayerSetup(
                key="home-1",
                name="Home",
                position="G",
                starter=True,
                minutes=24.0,
                team="home",
                season_minutes=24.0,
                season={"points": 10.0, "rebounds": 4.0, "assists": 3.0, "threes": 1.0},
            ),
        ),
        game_date="2026-12-25",
        market_margin=4.5,
        market_total=219.5,
    )

    async def fake_build(_event_id, _minutes, _score, *_args, **_kwargs):
        return setup, {
            "market_margin": 4.5,
            "market_total": 219.5,
            "_lineup_token": "t",
            "_odds": {"as_of": None},
        }

    monkeypatch.setattr("app.domains.nba.routes.build_run_setup", fake_build)
    response = client.post(
        "/api/nba/simulations/401810001",
        json={"minutes": {}, "score": None},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Simulations are temporarily unavailable."


def test_started_game_setup_returns_409(monkeypatch) -> None:
    from app.domains.nba.simulation.service import SimulationError

    async def started(_event_id, *_args, **_kwargs):
        raise SimulationError("Game has started", status_code=409)

    monkeypatch.setattr("app.domains.nba.routes.load_setup_payload", started)
    monkeypatch.setattr("app.domains.nba.routes.saved_result", lambda _event_id: None)
    response = client.get("/api/nba/simulations/401810001/setup")
    assert response.status_code == 409


def test_started_game_setup_returns_the_saved_result(monkeypatch) -> None:
    from app.domains.nba.simulation.service import SimulationError

    async def started(_event_id, *_args, **_kwargs):
        raise SimulationError("Game has started", status_code=409)

    saved = {
        "payload": {
            "espn_event_id": "401810001",
            "status": "scheduled",
            "start_time_et": "2026-12-26T19:00:00",
            "game_date": "2026-12-26",
            "away": {
                "abbrev": "NYK",
                "name": "Knicks",
                "players": [
                    {
                        "key": "away 0",
                        "name": "Away 0",
                        "starter": True,
                        "default_minutes": 30,
                    }
                ],
            },
            "home": {
                "abbrev": "BOS",
                "name": "Celtics",
                "players": [
                    {
                        "key": "home 0",
                        "name": "Home 0",
                        "starter": True,
                        "default_minutes": 30,
                    }
                ],
            },
            "market_margin": None,
            "market_total": None,
            "books": [],
        },
        "default_minutes": {},
    }
    monkeypatch.setattr("app.domains.nba.routes.load_setup_payload", started)
    monkeypatch.setattr("app.domains.nba.routes.saved_result", lambda _event_id: saved)
    monkeypatch.setattr(
        "app.domains.nba.routes.listed_games",
        lambda: {
            "date": "2026-12-26",
            "games": [
                {
                    "espn_event_id": "401810001",
                    "id": "401810001",
                    "status": "final",
                }
            ],
        },
    )
    response = client.get("/api/nba/simulations/401810001/setup")
    assert response.status_code == 200
    body = response.json()
    assert body["espn_event_id"] == "401810001"
    assert body["away"]["abbrev"] == "NYK"
    assert body["home"]["abbrev"] == "BOS"
    assert body["status"] == "final"


def test_custom_limit_uses_forwarded_ip_from_the_proxy(monkeypatch) -> None:
    from app.domains.nba import routes as nba_routes

    nba_routes._SIM_CUSTOM.clear()
    monkeypatch.setattr(nba_routes, "_SIM_CUSTOM_LIMIT", 1)
    monkeypatch.setattr(
        "app.domains.nba.simulation.service.SIMULATION_ENGINE", "placeholder"
    )

    async def fake_build(*_args, **_kwargs):
        from app.domains.nba.simulation.engine import GameSetup

        setup = GameSetup(
            event_id="401810001",
            away_abbrev="NYK",
            home_abbrev="BOS",
            players=(),
        )
        return setup, {
            "market_margin": None,
            "market_total": None,
            "_lineup_token": "",
            "_odds": {"as_of": None},
            "_away_rows": [],
            "_home_rows": [],
        }

    monkeypatch.setattr(nba_routes, "build_run_setup", fake_build)
    monkeypatch.setattr(
        nba_routes,
        "run_simulation",
        lambda *args, **kwargs: {
            "run_id": "r1",
            "runs": 1,
            "as_of": "2026-12-25T00:00:00Z",
            "engine": {"mode": "placeholder", "is_placeholder": True},
            "setup": {"event_id": "401810001", "minutes": {}, "score": None},
            "away_score": 100,
            "home_score": 100,
            "away_win_pct": 0.5,
            "home_win_pct": 0.5,
            "home_margin": 0,
            "total": 200,
            "margin_hist": [],
            "total_hist": [],
            "box_score": [],
        },
    )
    monkeypatch.setattr(
        nba_routes,
        "get_run",
        lambda _run_id: {
            "result": type("R", (), {"team_score": __import__("numpy").array([[100, 100]])})()
        },
    )
    headers_a = {"X-Forwarded-For": "203.0.113.10"}
    headers_b = {"X-Forwarded-For": "203.0.113.11"}
    first = client.post(
        "/api/nba/simulations/401810001",
        json={"minutes": {"tatum": 30}, "score": None},
        headers=headers_a,
    )
    second_same = client.post(
        "/api/nba/simulations/401810001",
        json={"minutes": {"tatum": 28}, "score": None},
        headers=headers_a,
    )
    other = client.post(
        "/api/nba/simulations/401810001",
        json={"minutes": {"tatum": 30}, "score": None},
        headers=headers_b,
    )
    assert first.status_code != 429
    assert second_same.status_code == 429
    assert other.status_code != 429


def test_expired_run_returns_404(monkeypatch) -> None:
    from app.domains.nba.simulation.service import SimulationError

    def missing(_run_id):
        raise SimulationError("run not found", status_code=404)

    monkeypatch.setattr("app.domains.nba.routes.get_run", missing)
    response = client.get("/api/nba/simulations/runs/missing/bets?book=draftkings")
    assert response.status_code == 404


def test_started_game_bets_use_the_saved_payload(monkeypatch) -> None:
    from app.domains.nba.simulation.engine import GameSetup, SimulationRuns
    from app.domains.nba.simulation.service import SimulationError
    import numpy as np

    setup = GameSetup(
        event_id="401810001",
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
    saved = {
        "summary": {"run_id": "abc"},
        "signature": {"away": {"starters": [], "out": []}, "home": {"starters": [], "out": []}},
        "payload": {
            "espn_event_id": "401810001",
            "_odds": {"as_of": "2026-12-26T00:00:00Z", "by_book": {}},
            "_away_rows": [],
            "_home_rows": [],
        },
    }

    async def started(_event_id, *_args, **_kwargs):
        raise SimulationError("Game has started", status_code=409)

    async def fake_quotes(payload, book, score_targeted=False):
        assert payload["espn_event_id"] == "401810001"
        return {
            "quotes": [],
            "books_same_line": {},
            "stale_books": set(),
            "stale": False,
            "props_unavailable": False,
            "odds_as_of": "2026-12-26T00:00:00Z",
        }

    monkeypatch.setattr("app.domains.nba.routes.get_run", lambda _run_id: stored)
    monkeypatch.setattr("app.domains.nba.routes.saved_result", lambda _event_id: saved)
    monkeypatch.setattr("app.domains.nba.routes.load_setup_payload", started)
    monkeypatch.setattr("app.domains.nba.routes.quotes_for_book", fake_quotes)
    response = client.get("/api/nba/simulations/runs/abc/bets?book=draftkings")
    assert response.status_code == 200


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

    async def fake_setup(_event_id, *_args, **_kwargs):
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


def test_ready_returns_a_finished_run_and_never_simulates(monkeypatch) -> None:
    from app.domains.nba import routes as nba_routes
    from app.domains.nba.simulation.engine import GameSetup, PlayerSetup
    from app.domains.nba.simulation.service import clear_simulation_cache

    monkeypatch.setattr(
        "app.domains.nba.simulation.service.SIMULATION_ENGINE", "placeholder"
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.placeholder.PlaceholderEngine.default_runs", 200
    )
    clear_simulation_cache()
    setup = GameSetup(
        event_id="401810001",
        away_abbrev="NYK",
        home_abbrev="BOS",
        players=tuple(
            PlayerSetup(
                key=f"{side}-1",
                name=side,
                position="G",
                starter=True,
                minutes=36.0,
                team=side,
                season_minutes=36.0,
                season={"points": 25.0, "rebounds": 5.0, "assists": 5.0, "threes": 2.0},
            )
            for side in ("away", "home")
        ),
        market_margin=4.5,
        market_total=219.5,
    )

    async def fake_build(_event_id, _minutes, _score, *_args, **_kwargs):
        return setup, {
            "market_margin": 4.5,
            "market_total": 219.5,
            "_lineup_token": "t",
            "_odds": {"as_of": None},
            "_away_rows": [],
            "_home_rows": [],
        }

    monkeypatch.setattr(nba_routes, "build_run_setup", fake_build)
    url = "/api/nba/simulations/401810001"
    try:
        missing = client.get(f"{url}/ready")
        assert missing.status_code == 200
        assert missing.json() is None

        ran = client.post(url, json={"minutes": {}, "score": None}).json()
        ready = client.get(f"{url}/ready").json()
        assert ready["run_id"] == ran["run_id"]
        assert ready["cover_pct"] == ran["cover_pct"]
        assert ready["home_score_p10"] <= ready["home_score"] <= ready["home_score_p90"]
    finally:
        clear_simulation_cache()


def test_ready_is_null_when_the_engine_is_off(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.domains.nba.simulation.service.SIMULATION_ENGINE", "off"
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.service.visitor_engine_info",
        lambda: {
            "mode": "off",
            "is_placeholder": False,
            "supports_score_target": False,
            "uses_market_lines": False,
            "runs": 10000,
            "custom_runs": True,
            "game_bets": True,
        },
    )
    response = client.get("/api/nba/simulations/401810001/ready")
    assert response.status_code == 200
    assert response.json() is None
