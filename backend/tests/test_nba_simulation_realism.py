"""Minutes, spread and team-strength fixes in the nba_v1 engine."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

pd = pytest.importorskip("pandas")

SERVICE = Path(__file__).resolve().parents[2] / "services" / "nba-simulation"
DATA = SERVICE / "data" / "silver" / "nba" / "2026-27" / "regular_season" / "player_gamelogs.parquet"
if str(SERVICE) not in sys.path:
    sys.path.insert(0, str(SERVICE))


def _logs(results):
    rows = []
    for i, (home, away, home_pts, away_pts) in enumerate(results):
        date = pd.Timestamp("2026-11-01") + pd.Timedelta(days=i)
        for team, other, pts, opp, sign in (
            (home, away, home_pts, away_pts, "vs."),
            (away, home, away_pts, home_pts, "@"),
        ):
            rows.append(
                {
                    "season_year": "2026-27",
                    "game_id": f"g{i}",
                    "game_date": date,
                    "team_id": team,
                    "team_abbreviation": team,
                    "matchup": f"{team} {sign} {other}",
                    "team_pts": pts,
                    "opp_pts": opp,
                }
            )
    return pd.DataFrame(rows)


def test_rating_favors_the_team_that_wins_and_ignores_later_games():
    from game_simulation_engine.team_outcome.team_rating import expected_margin

    results = [("AAA", "BBB", 115, 105), ("BBB", "AAA", 100, 110)] * 5
    logs = _logs(results)
    before = "2026-11-11"
    strong_home = expected_margin(logs, "AAA", "BBB", before)
    weak_home = expected_margin(logs, "BBB", "AAA", before)
    assert strong_home > 3
    assert weak_home < -3
    later = _logs(results + [("BBB", "AAA", 150, 90)] * 3)
    assert expected_margin(later, "AAA", "BBB", before) == pytest.approx(strong_home)


def test_rating_waits_for_enough_games():
    from game_simulation_engine.team_outcome.team_rating import expected_margin

    logs = _logs([("AAA", "BBB", 115, 105)] * 4)
    assert expected_margin(logs, "AAA", "BBB", "2026-12-01") is None


needs_data = pytest.mark.skipif(not DATA.is_file(), reason="nba-simulation data is not installed")


def _payload(runtime, home="ORL", away="CHI", date="2026-12-10", runs=300, out=(), **extra):
    logs = runtime.load_state()["logs"]
    box = logs[logs["game_date"].eq(pd.Timestamp(date))]
    players = []
    for side, team in (("home", home), ("away", away)):
        mine = box[box["team_abbreviation"].eq(team)]
        played = set(mine["player_id"])
        starters = set(mine.loc[mine["start_position"].str.strip().ne(""), "player_id"])
        for row in runtime._roster_from_logs(logs, team, date).itertuples(index=False):
            players.append(
                {
                    "key": str(row.player_id),
                    "name": row.player_name,
                    "team": side,
                    "starter": row.player_id in starters and str(row.player_id) not in out,
                    "out": row.player_id not in played or str(row.player_id) in out,
                }
            )
    return {
        "game_date": date, "home": home, "away": away, "players": players,
        "runs": runs, "seed": 7, **extra,
    }


@pytest.mark.nba_engine
@needs_data
def test_out_players_are_left_out_of_the_minutes_model(monkeypatch):
    pytest.importorskip("xgboost")
    import runtime

    seen = {}
    original = runtime._predict_minutes

    def spy(logs, tonight, starters, saved):
        seen["ids"] = {str(pid) for pid in tonight["player_id"]}
        return original(logs, tonight, starters, saved)

    monkeypatch.setattr(runtime, "_predict_minutes", spy)
    payload = _payload(runtime)
    prepared = runtime.prepare_game(payload)
    out = {player["key"] for player in payload["players"] if player["out"]}
    assert out
    assert not out & seen["ids"]
    for sheet in prepared["sheets"].values():
        assert sheet["proj_min"].sum() == pytest.approx(240)


@pytest.mark.nba_engine
@needs_data
def test_set_minutes_hold_in_blowouts():
    pytest.importorskip("xgboost")
    import runtime

    payload = _payload(runtime)
    star = next(p["key"] for p in payload["players"] if p["starter"] and p["team"] == "home")
    result = runtime.simulate_game({**payload, "locked_minutes": {star: 20.0}})
    minutes = result["player_minutes"][:, result["player_keys"].tolist().index(star)]
    score = result["team_score"].astype(int)
    assert (np.abs(score[:, 1] - score[:, 0]) >= 20).any()
    # Overtime adds minutes on top; a regulation game is exactly the set value.
    assert minutes.min() == pytest.approx(20.0, abs=1e-3)
    assert np.isclose(minutes, 20.0, atol=1e-3).mean() > 0.85


@pytest.mark.nba_engine
@needs_data
def test_model_mode_uses_the_rating_but_vegas_does_not(monkeypatch):
    pytest.importorskip("xgboost")
    import runtime

    payload = _payload(runtime)
    monkeypatch.setattr(runtime, "expected_margin", lambda *a: 20.0)
    high = runtime.simulate_game(payload)["team_score"].astype(int)
    monkeypatch.setattr(runtime, "expected_margin", lambda *a: -20.0)
    low = runtime.simulate_game(payload)["team_score"].astype(int)
    gap = (high[:, 1] - high[:, 0]).mean() - (low[:, 1] - low[:, 0]).mean()
    assert 14 < gap < 26  # half of the 40-point change in the rating

    line = runtime.simulate_game({**payload, "market_margin": 6.0, "market_total": 224.0})
    score = line["team_score"].astype(int)
    assert (score[:, 1] - score[:, 0]).mean() == pytest.approx(6.0, abs=3.5)
    assert score.sum(axis=1).mean() == pytest.approx(224.0, abs=4.5)
