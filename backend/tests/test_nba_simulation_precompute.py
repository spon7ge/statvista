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
        lambda: SimpleNamespace(default_runs=2),
    )

    async def board():
        return SimpleNamespace(
            games=[SimpleNamespace(status="scheduled", espn_event_id="401909101", id="401909101")]
        )

    async def boom(*_args, **_kwargs):
        raise RuntimeError("player points must add up to the team score")

    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.get_today_scoreboard", board
    )
    monkeypatch.setattr("app.domains.nba.simulation.precompute.build_run_setup", boom)
    with caplog.at_level(logging.WARNING):
        await precompute_today()
    assert "401909101" in caplog.text
    assert "player points must add up to the team score" in caplog.text
