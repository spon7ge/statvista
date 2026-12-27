"""Custom-run and game-bet flags default off and gate the public routes."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import parse_simulation_flag
from app.main import app

client = TestClient(app)


def test_simulation_flags_default_off() -> None:
    assert parse_simulation_flag(None) is False
    assert parse_simulation_flag("") is False
    assert parse_simulation_flag("off") is False
    assert parse_simulation_flag("false") is False
    assert parse_simulation_flag("on") is True
    assert parse_simulation_flag("true") is True
    assert parse_simulation_flag("1") is True


def test_engine_info_reports_the_flags(monkeypatch) -> None:
    from app.domains.nba.simulation import service

    monkeypatch.setattr(service, "SIMULATION_CUSTOM_RUNS", False)
    monkeypatch.setattr(service, "SIMULATION_GAME_BETS", False)
    monkeypatch.setattr(service, "SIMULATION_ENGINE", "placeholder")
    info = service.engine_info()
    assert info["custom_runs"] is False
    assert info["game_bets"] is False

    monkeypatch.setattr(service, "SIMULATION_CUSTOM_RUNS", True)
    monkeypatch.setattr(service, "SIMULATION_GAME_BETS", True)
    info = service.engine_info()
    assert info["custom_runs"] is True
    assert info["game_bets"] is True


def test_post_returns_403_when_custom_runs_are_off_and_engine_is_never_called(
    monkeypatch,
) -> None:
    called = {"engine": False}

    def boom():
        called["engine"] = True
        raise AssertionError("engine should not be loaded")

    monkeypatch.setattr("app.domains.nba.routes.SIMULATION_CUSTOM_RUNS", False)
    monkeypatch.setattr("app.domains.nba.routes.load_engine", boom)
    monkeypatch.setattr("app.domains.nba.simulation.service.load_engine", boom)
    response = client.post(
        "/api/nba/simulations/401810001",
        json={"minutes": {}, "score": None},
    )
    assert response.status_code == 403
    assert called["engine"] is False
