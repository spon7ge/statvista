"""Precompute logs why a default run was skipped."""

from __future__ import annotations

import logging
from types import SimpleNamespace

import pytest

from app.domains.nba.simulation.precompute import precompute_today


@pytest.mark.asyncio
async def test_precompute_logs_the_skip_reason(monkeypatch, caplog) -> None:
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.SIMULATION_ENGINE", "nba_v1"
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.load_engine",
        lambda: SimpleNamespace(default_runs=2, data_date=None),
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.refresh_engine_health",
        lambda: {},
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.calendar_et_date",
        lambda: "2026-12-26",
    )

    async def slate():
        return {"slate_date": "2026-12-26", "games": []}

    async def board(_date):
        return SimpleNamespace(
            games=[
                SimpleNamespace(
                    status="scheduled",
                    espn_event_id="401909101",
                    id="401909101",
                    start_time_et="2026-12-26T19:00:00",
                    away=SimpleNamespace(abbrev="NYK", name="Knicks", logo_url=None),
                    home=SimpleNamespace(abbrev="BOS", name="Celtics", logo_url=None),
                )
            ]
        )

    async def lineup(*, away_abbr, home_abbr):
        five = [{"name": f"{away_abbr}{i}", "position": "G", "gtd": False} for i in range(5)]
        home = [{"name": f"{home_abbr}{i}", "position": "G", "gtd": False} for i in range(5)]
        return {
            "slate_date": "2026-12-26",
            "away": {"starters": five, "out": [], "questionable": []},
            "home": {"starters": home, "out": [], "questionable": []},
        }

    async def boom(*_args, **_kwargs):
        raise RuntimeError("player points must add up to the team score")

    monkeypatch.setattr("app.domains.nba.simulation.precompute.get_rotowire_slate", slate)
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.get_scoreboard_for_date", board
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.get_rotowire_game_lineup", lineup
    )
    monkeypatch.setattr("app.domains.nba.simulation.precompute.load_setup_payload", boom)
    monkeypatch.setattr("app.domains.nba.simulation.precompute.build_run_setup", boom)
    with caplog.at_level(logging.WARNING):
        await precompute_today()
    assert "401909101" in caplog.text
    assert "player points must add up to the team score" in caplog.text
