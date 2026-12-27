"""Score modes, starter changes, and season averages for NBA simulations."""

from __future__ import annotations

import asyncio
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from app.domains.nba.simulation.engine import GameSetup, PlayerSetup, SimulationRuns
from app.domains.nba.simulation.service import clear_simulation_cache
from app.main import app

client = TestClient(app)
EVENT = "401810001"


def _player(key: str, team: str, *, starter: bool = True, minutes: float = 30.0, out: bool = False) -> PlayerSetup:
    return PlayerSetup(
        key=key,
        name=key,
        position="G",
        starter=starter,
        minutes=0.0 if out else minutes,
        team=team,  # type: ignore[arg-type]
        season_minutes=30.0,
        season={"points": 10.0, "rebounds": 4.0, "assists": 3.0, "threes": 1.0},
        out=out,
    )


def _rows(side: str) -> list[dict]:
    keys = [f"{side}-{i}" for i in range(1, 7)]
    rows = []
    for index, key in enumerate(keys):
        rows.append(
            {
                "key": key,
                "name": key,
                "position": "G",
                "starter": index < 5,
                "gtd": False,
                "injury_status": "Out" if key == f"{side}-6" and side == "home" else None,
                "recent_minutes": 30.0 - index,
                "season_minutes": 30.0,
                "minutes": 0.0 if key == "home-6" else 40.0 if index < 5 else 20.0,
                "default_minutes": 0.0 if key == "home-6" else 40.0 if index < 5 else 20.0,
                "in_rotation": key != "home-6",
                "season": {"points": 10.0, "rebounds": 4.0, "assists": 3.0, "threes": 1.0},
                "pts": 10.0,
                "reb": 4.0,
                "ast": None if key == "away-2" else 3.0,
            }
        )
    return rows


def _payload(*, margin: float | None = 4.5, total: float | None = 219.5) -> dict:
    away = _rows("away")
    home = _rows("home")
    return {
        "espn_event_id": EVENT,
        "status": "scheduled",
        "start_time_et": "2026-12-24T19:00:00",
        "game_date": "2026-12-24",
        "away": {"abbrev": "NYK", "name": "New York", "players": away},
        "home": {"abbrev": "BOS", "name": "Boston", "players": home},
        "market_margin": margin,
        "market_total": total,
        "books": ["draftkings"],
        "engine": {
            "mode": "nba_v1",
            "is_placeholder": False,
            "supports_score_target": True,
            "uses_market_lines": True,
            "runs": 2,
        },
        "_away_rows": away,
        "_home_rows": home,
        "_odds": {"as_of": None, "by_book": {}},
        "_lineup_token": "t",
    }


class RecordingEngine:
    name = "nba_v1"
    version = "test"
    is_placeholder = False
    stats = ("points", "rebounds", "assists", "threes")
    supports_score_target = True
    uses_market_lines = True
    default_runs = 2
    data_date = None
    data_stale = False

    def __init__(self, delay: float = 0.0) -> None:
        self.seen: list[GameSetup] = []
        self.delay = delay
        self.calls = 0

    def simulate(self, setup: GameSetup, runs: int, seed: int) -> SimulationRuns:
        self.calls += 1
        self.seen.append(setup)
        if self.delay:
            time.sleep(self.delay)
        n = len(setup.players)
        stats = np.zeros((runs, n, 4), dtype=np.int16)
        scores = np.zeros((runs, 2), dtype=np.int16)
        for index, player in enumerate(setup.players):
            if player.out or player.minutes <= 0:
                continue
            stats[:, index, 0] = 10
            scores[:, 0 if player.team == "away" else 1] += 10
        return SimulationRuns(
            team_score=scores,
            player_stats=stats,
            player_keys=tuple(player.key for player in setup.players),
            stats=self.stats,
            player_minutes=np.array(
                [[player.minutes for player in setup.players]] * runs, dtype=np.float32
            ),
        )


def _patch_engine(monkeypatch, engine: RecordingEngine, payload: dict | None = None) -> None:
    packed = payload or _payload()

    async def fake_load(_event_id, *_args, **_kwargs):
        return packed

    monkeypatch.setattr("app.domains.nba.simulation.service.SIMULATION_ENGINE", "nba_v1")
    monkeypatch.setattr("app.domains.nba.routes.load_engine", lambda: engine)
    monkeypatch.setattr("app.domains.nba.simulation.assemble.load_engine", lambda: engine)
    monkeypatch.setattr("app.domains.nba.simulation.service.load_engine", lambda: engine)
    monkeypatch.setattr("app.domains.nba.routes.load_setup_payload", fake_load)
    monkeypatch.setattr("app.domains.nba.simulation.assemble.load_setup_payload", fake_load)
    async def fake_fresh(info):
        return info

    monkeypatch.setattr("app.domains.nba.routes.apply_data_freshness", fake_fresh)


@pytest.fixture(autouse=True)
def _clear_cache(monkeypatch):
    from app.domains.nba import routes as nba_routes

    monkeypatch.setattr("app.domains.nba.routes.SIMULATION_CUSTOM_RUNS", True)
    monkeypatch.setattr("app.domains.nba.routes.SIMULATION_GAME_BETS", True)
    monkeypatch.setattr("app.domains.nba.simulation.assemble.SIMULATION_GAME_BETS", True)
    monkeypatch.setattr("app.domains.nba.simulation.service.SIMULATION_CUSTOM_RUNS", True)
    monkeypatch.setattr("app.domains.nba.simulation.service.SIMULATION_GAME_BETS", True)
    monkeypatch.setattr("app.domains.nba.routes.listed_event_ids", lambda: {EVENT})
    monkeypatch.setattr(
        "app.domains.nba.routes.visitor_engine_info",
        lambda: {
            "mode": "nba_v1",
            "is_placeholder": False,
            "supports_score_target": True,
            "uses_market_lines": True,
            "runs": 2,
            "data_date": None,
            "data_stale": False,
            "custom_runs": True,
            "game_bets": True,
        },
    )
    clear_simulation_cache()
    nba_routes._SIM_CUSTOM.clear()
    yield
    clear_simulation_cache()
    nba_routes._SIM_CUSTOM.clear()


def test_model_sends_null_market_and_no_score_target(monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_engine(monkeypatch, engine)
    response = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={"minutes": {}, "score": None, "score_mode": "model"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["score_mode"] == "model"
    assert body["market_margin"] == 4.5
    assert body["market_total"] == 219.5
    assert body["cover_pct"] is not None
    assert body["over_pct"] is not None
    setup = engine.seen[0]
    assert setup.market_margin is None
    assert setup.market_total is None
    assert setup.score_target is None


def test_vegas_and_custom_still_send_market_or_score(monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_engine(monkeypatch, engine)
    vegas = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={"minutes": {}, "score": None, "score_mode": "vegas"},
    )
    custom = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={
            "minutes": {},
            "score": {"home_margin": 6.5, "total": 221.5},
            "score_mode": "custom",
        },
    )
    assert vegas.status_code == 200
    assert custom.status_code == 200
    vegas_setup, custom_setup = engine.seen
    assert vegas_setup.market_margin == 4.5
    assert vegas_setup.market_total == 219.5
    assert vegas_setup.score_target is None
    assert custom_setup.market_margin == 4.5
    assert custom_setup.market_total == 219.5
    assert custom_setup.score_target is not None
    assert custom_setup.score_target.home_margin == 6.5
    assert custom_setup.score_target.total == 221.5
    assert vegas.json()["cover_pct"] is None
    assert custom.json()["cover_pct"] is None
    assert vegas.json()["score_mode"] == "vegas"
    assert custom.json()["score_mode"] == "custom"


def test_vegas_and_model_are_different_runs(monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_engine(monkeypatch, engine)
    vegas = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={"score_mode": "vegas"},
    ).json()
    model = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={"score_mode": "model"},
    ).json()
    assert vegas["run_id"] != model["run_id"]
    assert engine.calls == 2


def test_vegas_and_model_do_not_share_an_inflight_run(monkeypatch) -> None:
    engine = RecordingEngine(delay=0.3)
    _patch_engine(monkeypatch, engine)

    async def both():
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as async_client:
            return await asyncio.gather(
                async_client.post(
                    f"/api/nba/simulations/{EVENT}", json={"score_mode": "vegas"}
                ),
                async_client.post(
                    f"/api/nba/simulations/{EVENT}", json={"score_mode": "model"}
                ),
            )

    vegas, model = asyncio.run(both())
    assert vegas.status_code == 200
    assert model.status_code == 200
    assert vegas.json()["run_id"] != model.json()["run_id"]
    assert vegas.json()["score_mode"] == "vegas"
    assert model.json()["score_mode"] == "model"
    assert engine.calls == 2


def test_model_runs_without_odds_and_vegas_does_not(monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_engine(monkeypatch, engine, _payload(margin=None, total=None))
    model = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={"score_mode": "model"},
    )
    vegas = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={"score_mode": "vegas"},
    )
    assert model.status_code == 200
    assert vegas.status_code == 422
    assert "Odds for this game aren't out yet" in vegas.json()["detail"]


def test_missing_score_mode_matches_today(monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_engine(monkeypatch, engine)
    default = client.post(f"/api/nba/simulations/{EVENT}", json={"minutes": {}, "score": None})
    custom = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={"minutes": {}, "score": {"home_margin": 1.5, "total": 220.0}},
    )
    assert default.status_code == 200
    assert custom.status_code == 200
    assert default.json()["score_mode"] == "vegas"
    assert custom.json()["score_mode"] == "custom"
    assert engine.seen[0].market_margin == 4.5
    assert engine.seen[0].score_target is None
    assert engine.seen[1].score_target is not None


def test_custom_without_score_and_score_with_other_mode_are_rejected(monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_engine(monkeypatch, engine)
    missing = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={"score_mode": "custom"},
    )
    mixed = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={"score_mode": "model", "score": {"home_margin": 1.0, "total": 220.0}},
    )
    assert missing.status_code == 422
    assert mixed.status_code == 422


def test_game_lines_are_priced_only_for_model(monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_engine(monkeypatch, engine)

    async def fake_quotes(payload, book, score_targeted=False):
        quotes = [
            {
                "kind": "total",
                "side": "over",
                "line": 10.5,
                "american": -110,
                "book": book,
            }
        ]
        if score_targeted:
            quotes = []
        return {
            "quotes": quotes,
            "books_same_line": {},
            "stale_books": set(),
            "stale": False,
            "props_unavailable": False,
            "odds_as_of": None,
        }

    monkeypatch.setattr("app.domains.nba.routes.quotes_for_book", fake_quotes)
    model = client.post(f"/api/nba/simulations/{EVENT}", json={"score_mode": "model"}).json()
    vegas = client.post(f"/api/nba/simulations/{EVENT}", json={"score_mode": "vegas"}).json()
    custom = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={"score_mode": "custom", "score": {"home_margin": 2.0, "total": 220.0}},
    ).json()
    model_bets = client.get(f"/api/nba/simulations/runs/{model['run_id']}/bets?book=draftkings").json()
    vegas_bets = client.get(f"/api/nba/simulations/runs/{vegas['run_id']}/bets?book=draftkings").json()
    custom_bets = client.get(f"/api/nba/simulations/runs/{custom['run_id']}/bets?book=draftkings").json()
    assert any(row["kind"] == "total" for row in model_bets["bets"])
    assert all(row["kind"] != "total" for row in vegas_bets["bets"])
    assert all(row["kind"] != "total" for row in custom_bets["bets"])


def test_changed_starters_reach_the_engine_and_make_a_new_run(monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_engine(monkeypatch, engine)
    first = client.post(f"/api/nba/simulations/{EVENT}", json={"score_mode": "vegas"}).json()
    changed = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={
            "score_mode": "vegas",
            "starters": {"away": ["away-1", "away-2", "away-3", "away-4", "away-6"]},
            "minutes": {"away-5": 20, "away-6": 40},
        },
    )
    assert changed.status_code == 200
    body = changed.json()
    assert body["run_id"] != first["run_id"]
    assert body["lineup_changed"] is True
    starters = {player.key for player in engine.seen[-1].players if player.team == "away" and player.starter}
    assert starters == {"away-1", "away-2", "away-3", "away-4", "away-6"}


@pytest.mark.parametrize(
    "starters",
    [
        {"away": ["away-1", "away-2", "away-3", "away-4"]},
        {"away": ["away-1", "away-1", "away-2", "away-3", "away-4"]},
        {"away": ["away-1", "away-2", "away-3", "away-4", "home-1"]},
        {"home": ["home-1", "home-2", "home-3", "home-4", "home-6"]},
    ],
)
def test_invalid_starters_are_rejected(monkeypatch, starters) -> None:
    engine = RecordingEngine()
    _patch_engine(monkeypatch, engine)
    response = client.post(
        f"/api/nba/simulations/{EVENT}",
        json={"score_mode": "vegas", "starters": starters},
    )
    assert response.status_code == 422


def test_setup_players_keep_null_season_averages(monkeypatch) -> None:
    payload = _payload()

    async def fake_load(_event_id, *_args, **_kwargs):
        return payload

    monkeypatch.setattr("app.domains.nba.routes.load_setup_payload", fake_load)
    response = client.get(f"/api/nba/simulations/{EVENT}/setup")
    assert response.status_code == 200
    players = {row["key"]: row for row in response.json()["away"]["players"]}
    assert players["away-1"]["pts"] == 10.0
    assert players["away-1"]["reb"] == 4.0
    assert players["away-2"]["ast"] is None
