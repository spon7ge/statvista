"""nba_v1 talks HTTP to the simulation service. CI uses a tiny fake."""

from __future__ import annotations

import io
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import pytest

from app.domains.nba.simulation.engine import GameSetup, PlayerSetup
from app.domains.nba.simulation.nba_v1 import NbaV1Engine, SimulationServiceError


def _player(key: str, team: str) -> PlayerSetup:
    return PlayerSetup(
        key=key,
        name=key,
        position="G",
        starter=True,
        minutes=24.0,
        team=team,  # type: ignore[arg-type]
        season_minutes=24.0,
        season={"points": 10.0, "rebounds": 4.0, "assists": 3.0, "threes": 1.0},
    )


def _setup() -> GameSetup:
    return GameSetup(
        event_id="401810001",
        away_abbrev="NYK",
        home_abbrev="BOS",
        players=(_player("away-1", "away"), _player("home-1", "home")),
        game_date="2026-12-10",
        market_margin=4.5,
        market_total=219.5,
    )


def _npz_bytes(*, bad_shape: bool = False) -> bytes:
    runs, players, stats = 4, 2, 4
    team = np.array([[100, 110], [98, 120], [105, 101], [99, 108]], dtype=np.int16)
    player_stats = np.zeros((runs, players, stats), dtype=np.int16)
    player_stats[:, 0, 0] = team[:, 0]
    player_stats[:, 1, 0] = team[:, 1]
    minutes = np.full((runs, players), 24.0, dtype=np.float32)
    if bad_shape:
        team = np.zeros((runs, 3), dtype=np.int16)
    buffer = io.BytesIO()
    np.savez_compressed(
        buffer,
        team_score=team,
        player_stats=player_stats,
        player_minutes=minutes,
        player_keys=np.array(["away-1", "home-1"]),
        stats=np.array(["points", "rebounds", "assists", "threes"]),
        data_date=np.array(["2026-12-13"]),
        unmatched=np.array([], dtype="U1"),
    )
    return buffer.getvalue()


class _FakeHandler(BaseHTTPRequestHandler):
    mode = "ok"

    def log_message(self, format, *args):  # noqa: A003
        return

    def do_GET(self):  # noqa: N802
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok": true, "data_date": "2026-12-13"}')
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)
        if self.mode == "down":
            self.send_response(503)
            self.end_headers()
            return
        if self.mode == "slow":
            import time

            time.sleep(2)
        payload = _npz_bytes(bad_shape=self.mode == "bad")
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.end_headers()
        self.wfile.write(payload)


@pytest.fixture
def fake_service():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        thread.join(timeout=2)


def test_nba_v1_reads_npz_from_the_service(fake_service, monkeypatch) -> None:
    monkeypatch.setenv("SIMULATION_ENGINE_URL", fake_service)
    _FakeHandler.mode = "ok"
    engine = NbaV1Engine(base_url=fake_service)
    result = engine.simulate(_setup(), runs=4, seed=7)
    assert result.team_score.shape == (4, 2)
    assert result.player_minutes is not None
    assert result.player_minutes.shape == (4, 2)
    assert result.data_date == "2026-12-13"
    assert engine.uses_market_lines is True
    assert engine.supports_score_target is True
    assert engine.is_placeholder is False


def test_nba_v1_same_seed_same_payload(fake_service) -> None:
    _FakeHandler.mode = "ok"
    engine = NbaV1Engine(base_url=fake_service)
    first = engine.simulate(_setup(), runs=4, seed=7)
    second = engine.simulate(_setup(), runs=4, seed=7)
    np.testing.assert_array_equal(first.team_score, second.team_score)


def test_nba_v1_service_down_raises(fake_service) -> None:
    _FakeHandler.mode = "down"
    engine = NbaV1Engine(base_url=fake_service, timeout=1)
    with pytest.raises(SimulationServiceError):
        engine.simulate(_setup(), runs=4, seed=1)


def test_nba_v1_bad_shape_raises(fake_service) -> None:
    _FakeHandler.mode = "bad"
    engine = NbaV1Engine(base_url=fake_service)
    with pytest.raises(SimulationServiceError):
        engine.simulate(_setup(), runs=4, seed=1)


def test_nba_v1_unreachable_raises() -> None:
    engine = NbaV1Engine(base_url="http://127.0.0.1:1", timeout=0.2)
    with pytest.raises(SimulationServiceError):
        engine.simulate(_setup(), runs=4, seed=1)


def test_nba_v1_waits_long_enough_for_a_queued_run() -> None:
    engine = NbaV1Engine(base_url="http://127.0.0.1:1")
    assert engine.timeout >= 360
