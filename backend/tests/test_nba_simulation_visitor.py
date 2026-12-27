"""Visitor simulations: model-mode precompute, saved results, and listing."""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.domains.nba.simulation.engine import GameSetup, PlayerSetup, SimulationRuns
from app.domains.nba.simulation.lineups import (
    clear_saved_lineups,
    save_usable_lineup,
)
from app.domains.nba.simulation.precompute import listed_games, precompute_today, set_listed_games
from app.domains.nba.simulation.service import clear_simulation_cache
from app.domains.nba.simulation.store import (
    clear_saved_results,
    load_saved_results,
    saved_result,
    set_store_dir,
)
from app.main import app

ET = ZoneInfo("America/New_York")
EVENT = "401810001"
OTHER = "401810002"
client = TestClient(app)


def _five(prefix: str) -> list[dict]:
    return [{"name": f"{prefix} {i}", "position": "G", "gtd": False} for i in range(5)]


def _lineup(*, slate="2026-12-26", away_out=None, home_starters=None, confirmed=False):
    return {
        "slate_date": slate,
        "confirmed": confirmed,
        "away": {
            "starters": _five("Away"),
            "out": list(away_out or []),
            "questionable": [],
        },
        "home": {
            "starters": home_starters or _five("Home"),
            "out": [],
            "questionable": [],
        },
    }


def _game(event_id=EVENT, status="scheduled", start="2026-12-26T19:00:00"):
    return SimpleNamespace(
        status=status,
        espn_event_id=event_id,
        id=event_id,
        start_time_et=start,
        away=SimpleNamespace(abbrev="NYK", name="Knicks", logo_url=None, score=None),
        home=SimpleNamespace(abbrev="BOS", name="Celtics", logo_url=None, score=None),
    )


def _players():
    rows = []
    for team, prefix in (("away", "Away"), ("home", "Home")):
        for i in range(6):
            rows.append(
                PlayerSetup(
                    key=f"{prefix.lower()} {i}",
                    name=f"{prefix} {i}",
                    position="G",
                    starter=i < 5,
                    minutes=30.0,
                    team=team,
                    season_minutes=30.0,
                    season={"points": 10.0, "rebounds": 4.0, "assists": 3.0, "threes": 1.0},
                )
            )
    return tuple(rows)


class RecordingEngine:
    name = "nba_v1"
    version = "v1"
    is_placeholder = False
    stats = ("points", "rebounds", "assists", "threes")
    supports_score_target = True
    uses_market_lines = True
    default_runs = 2
    data_date = "2026-12-25"
    data_stale = False

    def __init__(self) -> None:
        self.calls = 0
        self.modes: list[str | None] = []
        self.fail = False

    def simulate(self, setup, runs, seed):
        self.calls += 1
        self.modes.append(setup.score_mode)
        if self.fail:
            raise ValueError("boom")
        n = len(setup.players)
        stats = np.zeros((runs, n, 4), dtype=np.int16)
        scores = np.zeros((runs, 2), dtype=np.int16)
        for index, player in enumerate(setup.players):
            if player.out or player.minutes <= 0:
                continue
            stats[:, index, 0] = 10
            scores[:, 0 if player.team == "away" else 1] += 10
        minutes = np.array(
            [[0.0 if player.out or player.minutes <= 0 else 1.0 for player in setup.players]]
            * runs,
            dtype=np.float32,
        )
        return SimulationRuns(
            team_score=scores,
            player_stats=stats,
            player_keys=tuple(player.key for player in setup.players),
            stats=self.stats,
            player_minutes=minutes,
        )


@pytest.fixture
def store(tmp_path, monkeypatch):
    set_store_dir(tmp_path)
    clear_saved_results()
    clear_saved_lineups()
    clear_simulation_cache()
    set_listed_games(None, [])
    yield tmp_path
    clear_saved_results()
    clear_saved_lineups()
    clear_simulation_cache()
    set_listed_games(None, [])


def _patch_loop(monkeypatch, engine, lineup, games=None, board_games=None, today="2026-12-26"):
    monkeypatch.setattr("app.domains.nba.simulation.precompute.SIMULATION_ENGINE", "nba_v1")
    monkeypatch.setattr("app.domains.nba.simulation.precompute.load_engine", lambda: engine)
    monkeypatch.setattr("app.domains.nba.simulation.precompute.refresh_engine_health", lambda: {})
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.calendar_et_date", lambda: today
    )
    monkeypatch.setattr(
        "app.domains.nba.simulation.lineups.calendar_et_date", lambda: today
    )

    async def slate():
        if lineup is None:
            return None
        return {"slate_date": lineup.get("slate_date"), "games": []}

    async def board(_date):
        return SimpleNamespace(games=board_games or games or [_game()])

    async def current_status(_date, event_id):
        for item in board_games or games or [_game()]:
            if (item.espn_event_id or item.id) == event_id:
                return item.status
        return None

    async def game_lineup(*, away_abbr, home_abbr):
        return lineup

    async def fake_setup(event_id, passed=None, contact_engine=True, allow_started=False):
        resolved = passed or lineup
        players = []
        for side, prefix in (("away", "away"), ("home", "home")):
            for i in range(6):
                name = f"{'Away' if side == 'away' else 'Home'} {i}"
                out = name in ((resolved or {}).get(side) or {}).get("out", [])
                players.append(
                    {
                        "key": f"{prefix} {i}",
                        "name": name,
                        "position": "G",
                        "starter": i < 5,
                        "gtd": False,
                        "injury_status": "Out" if out else None,
                        "default_minutes": 0 if out else 30,
                        "in_rotation": not out,
                        "pts": 10,
                        "reb": 4,
                        "ast": 3,
                    }
                )
        away = [row for row in players if row["key"].startswith("away")]
        home = [row for row in players if row["key"].startswith("home")]
        matched = {
            "away": {
                "starters": [f"away {i}" for i in range(5)],
                "out": [
                    f"away {name.split()[-1]}"
                    for name in ((resolved or {}).get("away") or {}).get("out") or []
                    if name.startswith("Away")
                ],
                "questionable": [],
            },
            "home": {
                "starters": [f"home {i}" for i in range(5)],
                "out": [],
                "questionable": [],
            },
        }
        if resolved and resolved.get("home", {}).get("starters"):
            names = [row["name"] for row in resolved["home"]["starters"]]
            matched["home"]["starters"] = [
                f"home {name.split()[-1]}" for name in names if name.startswith("Home")
            ]
        return {
            "espn_event_id": event_id,
            "status": "scheduled",
            "start_time_et": "2026-12-26T19:00:00",
            "game_date": "2026-12-26",
            "away": {"abbrev": "NYK", "name": "Knicks", "players": away},
            "home": {"abbrev": "BOS", "name": "Celtics", "players": home},
            "market_margin": None,
            "market_total": None,
            "books": [],
            "engine": {"mode": "nba_v1"},
            "_away_rows": away,
            "_home_rows": home,
            "_odds": {"as_of": None, "by_book": {}},
            "_lineup_token": "t",
            "_matched_lineup": matched,
            "_rotowire_lineup": resolved,
        }

    async def fake_build(event_id, minutes, score, score_mode=None, starters=None, lineup=None, contact_engine=True, allow_started=False):
        payload = await fake_setup(event_id, lineup)
        matched = payload.get("_matched_lineup") or {}
        players = []
        for player in _players():
            side = player.team
            starters = set((matched.get(side) or {}).get("starters") or [])
            outs = set((matched.get(side) or {}).get("out") or [])
            players.append(
                PlayerSetup(
                    key=player.key,
                    name=player.name,
                    position=player.position,
                    starter=player.key in starters,
                    minutes=0.0 if player.key in outs else player.minutes,
                    team=player.team,
                    season_minutes=player.season_minutes,
                    season=player.season,
                    out=player.key in outs,
                )
            )
        setup = GameSetup(
            event_id=event_id,
            away_abbrev="NYK",
            home_abbrev="BOS",
            players=tuple(players),
            score_mode=score_mode or "model",
            market_margin=None,
            market_total=None,
        )
        payload["_lineup_token"] = str(matched)
        return setup, payload

    monkeypatch.setattr("app.domains.nba.simulation.precompute.get_rotowire_slate", slate)
    monkeypatch.setattr("app.domains.nba.simulation.precompute.get_scoreboard_for_date", board)
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.current_nba_game_status", current_status
    )
    monkeypatch.setattr("app.domains.nba.simulation.precompute.get_rotowire_game_lineup", game_lineup)
    monkeypatch.setattr("app.domains.nba.simulation.precompute.load_setup_payload", fake_setup)
    monkeypatch.setattr("app.domains.nba.simulation.precompute.build_run_setup", fake_build)
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute._stats_ready",
        lambda _engine: _true(),
    )


async def _true():
    return True


@pytest.mark.asyncio
async def test_loop_runs_in_model_mode_without_odds(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    assert engine.calls == 1
    assert engine.modes == ["model"]
    assert saved_result(EVENT) is not None


@pytest.mark.asyncio
async def test_changed_starter_or_new_out_runs_once(store, monkeypatch) -> None:
    engine = RecordingEngine()
    lineup = _lineup()
    _patch_loop(monkeypatch, engine, lineup)
    await precompute_today()
    assert engine.calls == 1

    changed = _lineup(home_starters=_five("Home")[:4] + [{"name": "Home 5", "position": "C", "gtd": False}])
    _patch_loop(monkeypatch, engine, changed)
    await precompute_today()
    assert engine.calls == 2
    await precompute_today()
    assert engine.calls == 2

    scratched = _lineup(away_out=["Away 5"])
    _patch_loop(monkeypatch, engine, scratched)
    await precompute_today()
    assert engine.calls == 3


@pytest.mark.asyncio
async def test_odds_status_questionable_confirmed_and_age_do_not_rerun(store, monkeypatch) -> None:
    engine = RecordingEngine()
    lineup = _lineup()
    _patch_loop(monkeypatch, engine, lineup)
    await precompute_today()
    assert engine.calls == 1

    same = _lineup(confirmed=True)
    same["away"]["questionable"] = ["Away 5"]
    _patch_loop(monkeypatch, engine, same)
    engine.data_date = "2026-12-26"
    engine.version = "v2"

    from app.domains.nba.simulation import precompute as precompute_mod

    original_setup = precompute_mod.load_setup_payload

    async def odds_and_espn(event_id, passed=None, contact_engine=True):
        payload = await original_setup(event_id, passed, contact_engine=contact_engine)
        payload["market_margin"] = -6.5
        payload["market_total"] = 231.5
        for row in payload["away"]["players"]:
            if row["key"] == "away 0":
                row["injury_status"] = "Out"
        return payload

    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.load_setup_payload", odds_and_espn
    )
    await precompute_today()
    assert engine.calls == 1

    saved = saved_result(EVENT)
    saved["finished_at"] = "2026-12-26T00:00:00-05:00"
    await precompute_today()
    assert engine.calls == 1

    clear_saved_results()
    load_saved_results(today="2026-12-26")
    await precompute_today()
    assert engine.calls == 1


@pytest.mark.asyncio
async def test_bad_scrape_keeps_the_old_result(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    run_id = saved_result(EVENT)["summary"]["run_id"]

    _patch_loop(monkeypatch, engine, None)
    await precompute_today()
    assert saved_result(EVENT)["summary"]["run_id"] == run_id
    assert engine.calls == 1

    _patch_loop(monkeypatch, engine, _lineup(slate="2026-12-25"))
    await precompute_today()
    assert saved_result(EVENT)["summary"]["run_id"] == run_id
    assert engine.calls == 1

    short = _lineup()
    short["away"]["starters"] = _five("Away")[:4]
    _patch_loop(monkeypatch, engine, short)
    await precompute_today()
    assert saved_result(EVENT)["summary"]["run_id"] == run_id
    assert engine.calls == 1


@pytest.mark.asyncio
async def test_first_run_waits_for_stats_until_9am(store, monkeypatch) -> None:
    engine = RecordingEngine()
    engine.data_date = "2026-12-24"
    _patch_loop(monkeypatch, engine, _lineup())

    async def not_ready(_engine):
        return False

    monkeypatch.setattr("app.domains.nba.simulation.precompute._stats_ready", not_ready)
    await precompute_today()
    assert engine.calls == 0

    async def ready(_engine):
        return True

    monkeypatch.setattr("app.domains.nba.simulation.precompute._stats_ready", ready)
    await precompute_today()
    assert engine.calls == 1


@pytest.mark.asyncio
async def test_stats_ready_goes_ahead_at_9am(monkeypatch) -> None:
    from app.domains.nba.simulation import precompute as precompute_mod

    engine = RecordingEngine()
    engine.data_date = "2026-12-24"

    async def last_finished():
        return "2026-12-25"

    monkeypatch.setattr(precompute_mod, "_last_finished_before_today", last_finished)

    class Morning(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 26, 8, 59, tzinfo=ET)

    class Nine(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 26, 9, 0, tzinfo=ET)

    monkeypatch.setattr(precompute_mod, "datetime", Morning)
    assert await precompute_mod._stats_ready(engine) is False
    monkeypatch.setattr(precompute_mod, "datetime", Nine)
    assert await precompute_mod._stats_ready(engine) is True


@pytest.mark.asyncio
async def test_failed_run_keeps_old_result_and_retries(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    run_id = saved_result(EVENT)["summary"]["run_id"]
    engine.fail = True
    changed = _lineup(away_out=["Away 5"])
    _patch_loop(monkeypatch, engine, changed)
    await precompute_today()
    assert saved_result(EVENT)["summary"]["run_id"] == run_id
    engine.fail = False
    await precompute_today()
    assert engine.calls >= 3
    assert saved_result(EVENT)["summary"]["run_id"] != run_id


def test_fifteen_saved_games_remain_readable(store) -> None:
    from app.domains.nba.simulation.service import get_run
    from app.domains.nba.simulation.store import save_result

    engine = RecordingEngine()
    for index in range(15):
        event_id = f"4018100{index:02d}"
        setup = GameSetup(
            event_id=event_id,
            away_abbrev="NYK",
            home_abbrev="BOS",
            players=_players(),
            score_mode="model",
        )
        result = engine.simulate(setup, 2, 1)
        summary = {
            "run_id": f"run-{index}",
            "runs": 2,
            "as_of": "2026-12-26T12:00:00Z",
            "engine": {"mode": "nba_v1", "is_placeholder": False},
            "setup": {"event_id": event_id, "minutes": {}, "score": None},
            "away_score": 50,
            "home_score": 50,
            "away_win_pct": 0.5,
            "home_win_pct": 0.5,
            "home_margin": 0,
            "total": 100,
            "margin_hist": [],
            "total_hist": [],
            "box_score": [],
        }
        save_result(
            event_id,
            signature={"away": {"starters": [], "out": []}, "home": {"starters": [], "out": []}},
            slate_date="2026-12-26",
            setup=setup,
            engine=engine,
            result=result,
            summary=summary,
            payload={"away": {"players": []}, "home": {"players": []}},
        )
    for index in range(15):
        assert get_run(f"run-{index}")["summary"]["run_id"] == f"run-{index}"


def test_ready_does_not_contact_the_engine(store, monkeypatch) -> None:
    from app.domains.nba.simulation.store import save_result

    engine = RecordingEngine()
    setup = GameSetup(
        event_id=EVENT,
        away_abbrev="NYK",
        home_abbrev="BOS",
        players=_players(),
        score_mode="model",
    )
    result = engine.simulate(setup, 2, 1)
    summary = {
        "run_id": "ready-1",
        "runs": 2,
        "as_of": "2026-12-26T17:42:00Z",
        "engine": {
            "mode": "nba_v1",
            "is_placeholder": False,
            "supports_score_target": True,
            "uses_market_lines": True,
            "runs": 2,
        },
        "setup": {"event_id": EVENT, "minutes": {}, "score": None, "score_mode": "model"},
        "away_score": 50,
        "home_score": 50,
        "away_win_pct": 0.5,
        "home_win_pct": 0.5,
        "home_margin": 0,
        "total": 100,
        "margin_hist": [],
        "total_hist": [],
        "box_score": [],
        "score_mode": "model",
    }
    save_result(
        EVENT,
        signature={"away": {"starters": [], "out": []}, "home": {"starters": [], "out": []}},
        slate_date="2026-12-26",
        setup=setup,
        engine=engine,
        result=result,
        summary=summary,
        payload={
            "market_margin": 4.5,
            "market_total": 220.5,
            "start_time_et": "2026-12-26T19:00:00",
            "away": {"players": [{"key": "away 0", "name": "Away 0"}]},
            "home": {"players": [{"key": "home 0", "name": "Home 0"}]},
            "_odds": {"as_of": None},
        },
    )
    saved_result(EVENT)["finished_at"] = "2026-12-26T18:00:00-05:00"
    save_usable_lineup(EVENT, _lineup())
    set_listed_games(
        "2026-12-26",
        [{"espn_event_id": EVENT, "id": EVENT, "start_time_et": "2026-12-26T19:00:00"}],
    )

    def boom(*_args, **_kwargs):
        raise AssertionError("engine contacted")

    monkeypatch.setattr("app.domains.nba.simulation.service.load_engine", boom)
    monkeypatch.setattr("app.domains.nba.routes.load_engine", boom)
    monkeypatch.setattr("app.domains.nba.simulation.nba_v1.NbaV1Engine._refresh_health", boom)
    monkeypatch.setattr(
        "app.domains.nba.simulation.service.SIMULATION_ENGINE", "nba_v1"
    )
    monkeypatch.setattr(
        "app.domains.nba.routes.visitor_engine_info",
        lambda: {
            "mode": "nba_v1",
            "is_placeholder": False,
            "supports_score_target": True,
            "uses_market_lines": True,
            "runs": 2,
            "custom_runs": False,
            "game_bets": False,
        },
    )
    response = client.get(f"/api/nba/simulations/{EVENT}/ready")
    assert response.status_code == 200
    assert response.json()["run_id"] == "ready-1"


def test_bets_are_empty_while_updating(store, monkeypatch) -> None:
    from app.domains.nba.simulation.store import save_result

    engine = RecordingEngine()
    setup = GameSetup(
        event_id=EVENT,
        away_abbrev="NYK",
        home_abbrev="BOS",
        players=_players(),
        score_mode="model",
    )
    result = engine.simulate(setup, 2, 1)
    summary = {
        "run_id": "upd-1",
        "runs": 2,
        "as_of": "2026-12-26T17:42:00Z",
        "engine": {"mode": "nba_v1", "is_placeholder": False},
        "setup": {"event_id": EVENT, "minutes": {}, "score": None},
        "away_score": 50,
        "home_score": 50,
        "away_win_pct": 0.5,
        "home_win_pct": 0.5,
        "home_margin": 0,
        "total": 100,
        "margin_hist": [],
        "total_hist": [],
        "box_score": [],
    }
    save_result(
        EVENT,
        signature={
            "away": {"starters": ["away 0", "away 1", "away 2", "away 3", "away 4"], "out": []},
            "home": {"starters": ["home 0", "home 1", "home 2", "home 3", "home 4"], "out": []},
        },
        slate_date="2026-12-26",
        setup=setup,
        engine=engine,
        result=result,
        summary=summary,
        payload={
            "away": {
                "players": [{"key": f"away {i}", "name": f"Away {i}"} for i in range(6)]
            },
            "home": {
                "players": [{"key": f"home {i}", "name": f"Home {i}"} for i in range(6)]
            },
        },
    )
    changed = _lineup(away_out=["Away 5"])
    save_usable_lineup(EVENT, changed)
    monkeypatch.setattr(
        "app.domains.nba.simulation.lineups.calendar_et_date", lambda: "2026-12-26"
    )
    response = client.get("/api/nba/simulations/runs/upd-1/bets?book=draftkings")
    assert response.status_code == 200
    body = response.json()
    assert body["updating"] is True
    assert body["bets"] == []


@pytest.mark.asyncio
async def test_new_games_listed_only_when_rotowire_date_matches(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup(slate="2026-12-26"))
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.calendar_et_date", lambda: "2026-12-26"
    )
    await precompute_today()
    assert [game["espn_event_id"] for game in listed_games()["games"]] == [EVENT]

    set_listed_games(None, [])
    _patch_loop(monkeypatch, engine, _lineup(slate="2026-12-25"))
    await precompute_today()
    assert [game["espn_event_id"] for game in listed_games()["games"]] == [EVENT]


@pytest.mark.asyncio
async def test_yesterday_slate_stays_after_midnight_until_rotowire_flips(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(
        monkeypatch,
        engine,
        _lineup(slate="2026-12-26"),
        board_games=[_game(status="live")],
        today="2026-12-27",
    )
    await precompute_today()
    listed = listed_games()
    assert listed["date"] == "2026-12-26"
    assert [game["espn_event_id"] for game in listed["games"]] == [EVENT]
    assert listed["games"][0]["status"] == "live"
    assert engine.calls == 0


@pytest.mark.asyncio
async def test_incomplete_or_tomorrow_games_are_not_listed(store, monkeypatch) -> None:
    engine = RecordingEngine()
    short = _lineup()
    short["home"]["starters"] = _five("Home")[:4]
    _patch_loop(monkeypatch, engine, short)
    await precompute_today()
    assert listed_games()["games"] == []

    set_listed_games("2026-12-26", [])
    response = client.get("/api/nba/simulations/401899999/setup")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_listed_game_stays_when_the_next_scrape_fails(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    assert listed_games()["games"]
    _patch_loop(monkeypatch, engine, None)
    await precompute_today()
    assert [game["espn_event_id"] for game in listed_games()["games"]] == [EVENT]


@pytest.mark.asyncio
async def test_listed_game_stays_from_live_through_final(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    assert engine.calls == 1
    assert [game["espn_event_id"] for game in listed_games()["games"]] == [EVENT]

    for status in ("live", "halftime", "final"):
        _patch_loop(
            monkeypatch,
            engine,
            _lineup(),
            board_games=[_game(status=status)],
        )
        await precompute_today()
        listed = listed_games()["games"]
        assert [game["espn_event_id"] for game in listed] == [EVENT]
        assert listed[0]["status"] == status
        assert engine.calls == 1


@pytest.mark.asyncio
async def test_lineup_change_after_tip_does_not_rerun(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    assert engine.calls == 1
    run_id = saved_result(EVENT)["summary"]["run_id"]
    changed = _lineup(away_out=["Away 5"])
    _patch_loop(
        monkeypatch,
        engine,
        changed,
        board_games=[_game(status="live")],
    )
    await precompute_today()
    assert engine.calls == 1
    assert saved_result(EVENT)["summary"]["run_id"] == run_id


@pytest.mark.asyncio
async def test_run_that_finishes_after_tip_is_not_the_pregame_prediction(store, monkeypatch) -> None:
    from app.domains.nba.simulation.store import pregame_result, save_result

    engine = RecordingEngine()
    setup = GameSetup(
        event_id=EVENT,
        away_abbrev="NYK",
        home_abbrev="BOS",
        players=_players(),
        score_mode="model",
    )
    result = engine.simulate(setup, 2, 1)
    save_result(
        EVENT,
        signature={"away": {"starters": [], "out": []}, "home": {"starters": [], "out": []}},
        slate_date="2026-12-26",
        setup=setup,
        engine=engine,
        result=result,
        summary={
            "run_id": "late-1",
            "runs": 2,
            "as_of": "2026-12-27T06:30:00Z",
            "engine": {"mode": "nba_v1", "is_placeholder": False},
            "setup": {"event_id": EVENT, "minutes": {}, "score": None},
            "away_score": 50,
            "home_score": 50,
            "away_win_pct": 0.5,
            "home_win_pct": 0.5,
            "home_margin": 0,
            "total": 100,
            "margin_hist": [],
            "total_hist": [],
            "box_score": [],
        },
        payload={"away": {"players": []}, "home": {"players": []}},
    )
    saved_result(EVENT)["finished_at"] = "2026-12-27T01:30:00-05:00"
    monkeypatch.setattr(
        "app.domains.nba.simulation.store.datetime",
        type("D", (), {"now": staticmethod(lambda tz=None: datetime(2026, 12, 27, 1, 30, tzinfo=ET)), "fromisoformat": datetime.fromisoformat}),
    )
    assert pregame_result(EVENT, "2026-12-26T19:00:00") is None


def _save_model_run(event_id, run_id, *, start_time_et="2026-12-26T19:00:00"):
    from app.domains.nba.simulation.store import save_result

    engine = RecordingEngine()
    setup = GameSetup(
        event_id=event_id,
        away_abbrev="NYK",
        home_abbrev="BOS",
        players=_players(),
        score_mode="model",
    )
    result = engine.simulate(setup, 2, 1)
    save_result(
        event_id,
        signature={"away": {"starters": [], "out": []}, "home": {"starters": [], "out": []}},
        slate_date="2026-12-26",
        setup=setup,
        engine=engine,
        result=result,
        summary={
            "run_id": run_id,
            "runs": 2,
            "as_of": "2026-12-26T17:42:00Z",
            "engine": {
                "mode": "nba_v1",
                "is_placeholder": False,
                "supports_score_target": True,
                "uses_market_lines": True,
                "runs": 2,
            },
            "setup": {"event_id": event_id, "minutes": {}, "score": None, "score_mode": "model"},
            "away_score": 50,
            "home_score": 50,
            "away_win_pct": 0.5,
            "home_win_pct": 0.5,
            "home_margin": 0,
            "total": 100,
            "margin_hist": [],
            "total_hist": [],
            "box_score": [],
            "score_mode": "model",
        },
        payload={
            "espn_event_id": event_id,
            "start_time_et": start_time_et,
            "away": {"players": [{"key": "away 0", "name": "Away 0"}]},
            "home": {"players": [{"key": "home 0", "name": "Home 0"}]},
            "_odds": {"as_of": None},
        },
    )


def _patch_ready_engine(monkeypatch) -> None:
    def boom(*_args, **_kwargs):
        raise AssertionError("engine contacted")

    monkeypatch.setattr("app.domains.nba.simulation.service.load_engine", boom)
    monkeypatch.setattr("app.domains.nba.routes.load_engine", boom)
    monkeypatch.setattr("app.domains.nba.simulation.nba_v1.NbaV1Engine._refresh_health", boom)
    monkeypatch.setattr("app.domains.nba.simulation.service.SIMULATION_ENGINE", "nba_v1")
    monkeypatch.setattr(
        "app.domains.nba.routes.visitor_engine_info",
        lambda: {
            "mode": "nba_v1",
            "is_placeholder": False,
            "supports_score_target": True,
            "uses_market_lines": True,
            "runs": 2,
            "custom_runs": False,
            "game_bets": False,
        },
    )


def test_pre_tip_save_survives_a_later_post_tip_overwrite(store, monkeypatch) -> None:
    from app.domains.nba.simulation.store import pregame_result

    monkeypatch.setattr(
        "app.domains.nba.simulation.store.datetime",
        type(
            "D",
            (),
            {
                "now": staticmethod(lambda tz=None: datetime(2026, 12, 26, 18, 0, tzinfo=ET)),
                "fromisoformat": datetime.fromisoformat,
            },
        ),
    )
    _save_model_run(EVENT, "pre-1")
    assert saved_result(EVENT)["summary"]["run_id"] == "pre-1"

    monkeypatch.setattr(
        "app.domains.nba.simulation.store.datetime",
        type(
            "D",
            (),
            {
                "now": staticmethod(lambda tz=None: datetime(2026, 12, 26, 19, 2, tzinfo=ET)),
                "fromisoformat": datetime.fromisoformat,
            },
        ),
    )
    _save_model_run(EVENT, "late-2")
    saved = saved_result(EVENT)
    assert saved["summary"]["run_id"] == "pre-1"
    kept = pregame_result(EVENT, "2026-12-26T19:00:00")
    assert kept is not None
    assert kept["summary"]["run_id"] == "pre-1"


def test_ready_returns_null_when_saved_run_finished_at_or_after_tip(store, monkeypatch) -> None:
    _save_model_run(EVENT, "late-ready")
    saved_result(EVENT)["finished_at"] = "2026-12-26T19:00:00-05:00"
    save_usable_lineup(EVENT, _lineup())
    set_listed_games(
        "2026-12-26",
        [
            {
                "espn_event_id": EVENT,
                "id": EVENT,
                "start_time_et": "2026-12-26T19:00:00",
                "status": "live",
            }
        ],
    )
    _patch_ready_engine(monkeypatch)
    response = client.get(f"/api/nba/simulations/{EVENT}/ready")
    assert response.status_code == 200
    assert response.json() is None


def test_frozen_run_is_not_updating_after_tip(store, monkeypatch) -> None:
    _save_model_run(EVENT, "frozen-1")
    saved_result(EVENT)["finished_at"] = "2026-12-26T18:00:00-05:00"
    saved_result(EVENT)["signature"] = {
        "away": {"starters": ["away 0", "away 1", "away 2", "away 3", "away 4"], "out": []},
        "home": {"starters": ["home 0", "home 1", "home 2", "home 3", "home 4"], "out": []},
    }
    save_usable_lineup(EVENT, _lineup(away_out=["Away 5"]))
    monkeypatch.setattr(
        "app.domains.nba.simulation.lineups.calendar_et_date", lambda: "2026-12-26"
    )
    set_listed_games(
        "2026-12-26",
        [
            {
                "espn_event_id": EVENT,
                "id": EVENT,
                "start_time_et": "2026-12-26T19:00:00",
                "status": "live",
            }
        ],
    )
    _patch_ready_engine(monkeypatch)

    async def started(_event_id, *_args, **_kwargs):
        from app.domains.nba.simulation.service import SimulationError

        raise SimulationError("Game has started", status_code=409)

    async def fake_quotes(payload, book, score_targeted=False):
        return {
            "quotes": [],
            "books_same_line": {},
            "stale_books": set(),
            "stale": False,
            "props_unavailable": False,
            "odds_as_of": None,
        }

    monkeypatch.setattr("app.domains.nba.routes.load_setup_payload", started)
    monkeypatch.setattr("app.domains.nba.routes.quotes_for_book", fake_quotes)

    ready = client.get(f"/api/nba/simulations/{EVENT}/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["run_id"] == "frozen-1"
    assert body["updating"] is False

    bets = client.get("/api/nba/simulations/runs/frozen-1/bets?book=draftkings")
    assert bets.status_code == 200
    assert bets.json()["updating"] is False


@pytest.mark.asyncio
async def test_final_listed_game_carries_model_and_actual_scores(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    saved = saved_result(EVENT)
    saved["finished_at"] = "2026-12-26T18:00:00-05:00"
    game = _game(status="final")
    game.away.score = 113
    game.home.score = 123
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.closing_market",
        lambda date, away, home: {"margin": 5.5, "total": 222.5},
    )
    _patch_loop(monkeypatch, engine, _lineup(), board_games=[game])
    await precompute_today()
    card = listed_games()["games"][0]
    assert card["away_score"] == 113
    assert card["home_score"] == 123
    assert card["model_away_score"] == saved["summary"]["away_score"]
    assert card["model_home_score"] == saved["summary"]["home_score"]
    assert card["close_margin"] == 5.5
    assert card["close_total"] == 222.5
    assert card["pregame_saved"] is True


@pytest.mark.asyncio
async def test_live_listed_game_does_not_carry_grade_fields(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    saved_result(EVENT)["finished_at"] = "2026-12-26T18:00:00-05:00"
    game = _game(status="live")
    game.away.score = 50
    game.home.score = 48
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.closing_market",
        lambda date, away, home: {"margin": 5.5, "total": 222.5},
    )
    _patch_loop(monkeypatch, engine, _lineup(), board_games=[game])
    await precompute_today()
    card = listed_games()["games"][0]
    assert card["status"] == "live"
    assert "away_score" not in card
    assert "home_score" not in card
    assert "model_away_score" not in card
    assert "close_margin" not in card
    assert "pregame_saved" not in card


@pytest.mark.asyncio
async def test_final_listed_game_leaves_missing_close_blank(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    saved_result(EVENT)["finished_at"] = "2026-12-26T18:00:00-05:00"
    game = _game(status="final")
    game.away.score = 113
    game.home.score = 123
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.closing_market",
        lambda date, away, home: {"margin": None, "total": None},
    )
    _patch_loop(monkeypatch, engine, _lineup(), board_games=[game])
    await precompute_today()
    card = listed_games()["games"][0]
    assert card["close_margin"] is None
    assert card["close_total"] is None
    assert card["away_score"] == 113


@pytest.mark.asyncio
async def test_post_tip_save_is_not_graded_on_final_listed_game(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    await precompute_today()
    saved_result(EVENT)["finished_at"] = "2026-12-27T01:30:00-05:00"
    saved_result(EVENT)["status_at_save"] = "final"
    game = _game(status="final")
    game.away.score = 113
    game.home.score = 123
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.closing_market",
        lambda date, away, home: {"margin": 5.5, "total": 222.5},
    )
    _patch_loop(monkeypatch, engine, _lineup(), board_games=[game])
    await precompute_today()
    card = listed_games()["games"][0]
    assert card["pregame_saved"] is False
    assert card["model_away_score"] is None
    assert card["model_home_score"] is None
    assert card["away_score"] == 113
    assert card["home_score"] == 123


def test_ready_final_game_attaches_actual_score_and_close(store, monkeypatch) -> None:
    _save_model_run(EVENT, "grade-1")
    saved_result(EVENT)["finished_at"] = "2026-12-26T18:00:00-05:00"
    save_usable_lineup(EVENT, _lineup())
    set_listed_games(
        "2026-12-26",
        [
            {
                "espn_event_id": EVENT,
                "id": EVENT,
                "start_time_et": "2026-12-26T19:00:00",
                "game_date": "2026-12-26",
                "status": "final",
                "away": {"abbrev": "NYK", "name": "Knicks"},
                "home": {"abbrev": "BOS", "name": "Celtics"},
                "away_score": 113,
                "home_score": 123,
                "close_margin": 5.5,
                "close_total": 222.5,
                "pregame_saved": True,
            }
        ],
    )
    _patch_ready_engine(monkeypatch)
    response = client.get(f"/api/nba/simulations/{EVENT}/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["run_id"] == "grade-1"
    assert body["actual_away_score"] == 113
    assert body["actual_home_score"] == 123
    assert body["close_margin"] == 5.5
    assert body["close_total"] == 222.5


def test_ready_live_game_does_not_attach_grade_fields(store, monkeypatch) -> None:
    _save_model_run(EVENT, "live-1")
    saved_result(EVENT)["finished_at"] = "2026-12-26T18:00:00-05:00"
    save_usable_lineup(EVENT, _lineup())
    set_listed_games(
        "2026-12-26",
        [
            {
                "espn_event_id": EVENT,
                "id": EVENT,
                "start_time_et": "2026-12-26T19:00:00",
                "status": "live",
                "away_score": 50,
                "home_score": 48,
                "close_margin": 5.5,
                "close_total": 222.5,
            }
        ],
    )
    _patch_ready_engine(monkeypatch)
    response = client.get(f"/api/nba/simulations/{EVENT}/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["run_id"] == "live-1"
    assert body.get("actual_away_score") is None
    assert body.get("actual_home_score") is None
    assert body.get("close_margin") is None
    assert body.get("close_total") is None


def test_ready_final_game_returns_null_when_pregame_run_missing(store, monkeypatch) -> None:
    _save_model_run(EVENT, "late-final")
    saved_result(EVENT)["finished_at"] = "2026-12-27T01:30:00-05:00"
    save_usable_lineup(EVENT, _lineup())
    set_listed_games(
        "2026-12-26",
        [
            {
                "espn_event_id": EVENT,
                "id": EVENT,
                "start_time_et": "2026-12-26T19:00:00",
                "status": "final",
                "away_score": 113,
                "home_score": 123,
            }
        ],
    )
    _patch_ready_engine(monkeypatch)
    response = client.get(f"/api/nba/simulations/{EVENT}/ready")
    assert response.status_code == 200
    assert response.json() is None


def _patch_store_clock(monkeypatch, stamp: datetime) -> None:
    monkeypatch.setattr(
        "app.domains.nba.simulation.store.datetime",
        type(
            "D",
            (),
            {
                "now": staticmethod(lambda tz=None: stamp),
                "fromisoformat": datetime.fromisoformat,
            },
        ),
    )


@pytest.mark.asyncio
async def test_delayed_game_reruns_and_grades_after_original_tip(store, monkeypatch) -> None:
    from app.domains.nba.simulation.store import pregame_result

    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    _patch_store_clock(monkeypatch, datetime(2026, 12, 26, 18, 0, tzinfo=ET))
    await precompute_today()
    assert engine.calls == 1
    first_run = saved_result(EVENT)["summary"]["run_id"]

    _patch_store_clock(monkeypatch, datetime(2026, 12, 26, 19, 20, tzinfo=ET))
    changed = _lineup(away_out=["Away 5"])
    _patch_loop(
        monkeypatch,
        engine,
        changed,
        board_games=[_game(status="scheduled", start="2026-12-26T19:00:00")],
    )
    await precompute_today()
    assert engine.calls == 2
    saved = saved_result(EVENT)
    assert saved["summary"]["run_id"] != first_run
    later_run = saved["summary"]["run_id"]
    kept = pregame_result(EVENT, "2026-12-26T19:00:00", status="scheduled")
    assert kept is not None
    assert kept["summary"]["run_id"] == later_run

    game = _game(status="final")
    game.away.score = 113
    game.home.score = 123
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.closing_market",
        lambda date, away, home: {"margin": 5.5, "total": 222.5},
    )
    _patch_loop(monkeypatch, engine, changed, board_games=[game])
    await precompute_today()
    assert engine.calls == 2
    card = listed_games()["games"][0]
    assert card["pregame_saved"] is True
    assert card["model_away_score"] == saved["summary"]["away_score"]
    assert card["model_home_score"] == saved["summary"]["home_score"]

    save_usable_lineup(EVENT, changed)
    _patch_ready_engine(monkeypatch)
    ready = client.get(f"/api/nba/simulations/{EVENT}/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["run_id"] == later_run
    assert body["actual_away_score"] == 113
    assert body["actual_home_score"] == 123
    assert body["close_margin"] == 5.5
    assert body["close_total"] == 222.5


@pytest.mark.asyncio
async def test_stale_scheduled_status_does_not_grade_a_post_tip_finish(store, monkeypatch) -> None:
    engine = RecordingEngine()
    _patch_loop(monkeypatch, engine, _lineup())
    _patch_store_clock(monkeypatch, datetime(2026, 12, 26, 18, 0, tzinfo=ET))
    await precompute_today()
    assert engine.calls == 1
    pre_tip_run = saved_result(EVENT)["summary"]["run_id"]

    _patch_store_clock(monkeypatch, datetime(2026, 12, 26, 19, 20, tzinfo=ET))
    changed = _lineup(away_out=["Away 5"])
    _patch_loop(
        monkeypatch,
        engine,
        changed,
        board_games=[_game(status="scheduled", start="2026-12-26T19:00:00")],
    )

    async def current_status(_date, _event_id):
        return "live"

    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.current_nba_game_status",
        current_status,
    )
    await precompute_today()
    saved = saved_result(EVENT)
    assert saved["summary"]["run_id"] == pre_tip_run

    game = _game(status="final")
    game.away.score = 113
    game.home.score = 123
    monkeypatch.setattr(
        "app.domains.nba.simulation.precompute.closing_market",
        lambda date, away, home: {"margin": 5.5, "total": 222.5},
    )
    _patch_loop(monkeypatch, engine, changed, board_games=[game])
    await precompute_today()
    card = listed_games()["games"][0]
    assert card["pregame_saved"] is True
    assert saved_result(EVENT)["summary"]["run_id"] == pre_tip_run
    assert card["model_away_score"] == saved["summary"]["away_score"]
    assert card["model_home_score"] == saved["summary"]["home_score"]


def test_started_game_setup_reports_final_status(store, monkeypatch) -> None:
    from app.domains.nba.simulation.service import SimulationError

    _save_model_run(EVENT, "setup-final")
    saved_result(EVENT)["finished_at"] = "2026-12-26T18:00:00-05:00"
    saved_result(EVENT)["payload"].update(
        {
            "status": "scheduled",
            "game_date": "2026-12-26",
            "market_margin": None,
            "market_total": None,
            "books": [],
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
        }
    )
    save_usable_lineup(EVENT, _lineup())
    set_listed_games(
        "2026-12-26",
        [
            {
                "espn_event_id": EVENT,
                "id": EVENT,
                "start_time_et": "2026-12-26T19:00:00",
                "status": "final",
            }
        ],
    )
    _patch_ready_engine(monkeypatch)

    async def started(_event_id, *_args, **_kwargs):
        raise SimulationError("Game has started", status_code=409)

    monkeypatch.setattr("app.domains.nba.routes.load_setup_payload", started)
    response = client.get(f"/api/nba/simulations/{EVENT}/setup")
    assert response.status_code == 200
    assert response.json()["status"] == "final"
