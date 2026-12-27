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


def test_score_time_q4_trail_is_faster_and_takes_more_threes():
    from game_simulation_engine.simulations.score_time import lookup

    trail = lookup(margin=-16, quarter=4)
    lead = lookup(margin=10, quarter=4)
    close_q1 = lookup(margin=0, quarter=1)
    # Q4: a trailing team speeds up; a leading team uses more clock.
    assert trail.pace < 1.0 < lead.pace
    assert trail.three > lead.three
    # Effects are centered, so a close first quarter stays near the baseline.
    assert abs(close_q1.pace - 1.0) < 0.05
    assert abs(close_q1.three) < 0.02


def test_score_time_lookup_ignores_the_last_two_minutes():
    from game_simulation_engine.simulations.score_time import lookup

    live = lookup(margin=-12, quarter=4, seconds_left=180)
    late = lookup(margin=-12, quarter=4, seconds_left=90)
    assert live.pace != 1.0 or live.three != 0.0 or live.make != 0.0
    assert late.pace == 1.0
    assert late.three == 0.0
    assert late.make == 0.0


def _shot_row(game, action, team, home, away, n, shot_area="Restricted Area", shot_value=2):
    side = "h" if team == home else "v"
    return {
        "gameId": game,
        "player_id": 10 + (0 if team == home else 1),
        "actionType": action,
        "subType": "" if action != "Free Throw" else "1 of 2",
        "shotArea": shot_area if "Shot" in action else None,
        "team_id": team,
        "home_team_id": home,
        "away_team_id": away,
        "side": side,
        "shotValue": shot_value,
        "actionNumber": n,
    }


def _defense_box_and_pbp():
    """Two defenses: team 1 forces turnovers, team 2 does not."""
    box_rows, events = [], []
    home, soft, tough = 1, 2, 3
    for i, (game, away) in enumerate((("g0", tough), ("g1", tough), ("g2", soft), ("g3", soft))):
        date = pd.Timestamp("2026-11-01") + pd.Timedelta(days=i)
        for team in (home, away):
            box_rows.append(
                {
                    "game_id": game,
                    "game_date": date,
                    "player_id": 10 + (0 if team == home else 1),
                    "min": 32,
                    "fgm": 8,
                    "fga": 16,
                    "fg3_m": 2,
                    "fg3_a": 6,
                    "ftm": 4,
                    "fta": 4,
                    "tov": 2,
                }
            )
        n = 0
        for offense, defense in ((home, away), (away, home)):
            # 40 plays: the tough defense forces 12 turnovers, the soft one 4.
            forced = 12 if defense == tough else 4
            trips = 6 if defense == tough else 2
            shots = 40 - forced - trips
            for _ in range(forced):
                events.append(_shot_row(game, "Turnover", offense, home, away, n))
                n += 1
            for _ in range(trips):
                events.append(_shot_row(game, "Free Throw", offense, home, away, n))
                n += 1
            for k in range(shots):
                made = "Made Shot" if k % 2 == 0 else "Missed Shot"
                events.append(_shot_row(game, made, offense, home, away, n))
                n += 1
    return pd.DataFrame(box_rows), pd.DataFrame(events)


def test_defense_event_priors_are_finite_when_teams_differ():
    from game_simulation_engine.scoring.scoring import fit_defense_event_priors

    rows = []
    for team, tov, plays in ((1, 80, 800), (2, 120, 800), (3, 100, 800), (4, 90, 800)):
        rows.append({"team_id": team, "tov": tov, "ft_trip": 60, "plays": plays})
    priors = fit_defense_event_priors(pd.DataFrame(rows))
    assert priors["tov"] > 0
    assert np.isfinite(priors["tov"])


def test_forced_turnover_defense_raises_opponent_tov_share():
    from game_simulation_engine.scoring.scoring import Scoring

    box, pbp = _defense_box_and_pbp()
    scoring = Scoring(box, pbp=pbp, defense_events=True)
    tough = scoring.defense(3, before="2026-12-01")
    soft = scoring.defense(2, before="2026-12-01")
    assert tough["tov"] > 1.0 > soft["tov"]

    posterior = scoring.rate_posterior([10], before="2026-12-01")
    rng = np.random.default_rng(0)
    vs_tough = scoring.draw_rates(posterior, rng, defense=tough)[10]
    rng = np.random.default_rng(0)
    vs_soft = scoring.draw_rates(posterior, rng, defense=soft)[10]
    mix = scoring.mix
    assert vs_tough["tov"] > vs_soft["tov"]
    assert sum(vs_tough[name] for name in mix) == pytest.approx(1.0)
    assert sum(vs_soft[name] for name in mix) == pytest.approx(1.0)


def test_defense_events_off_leaves_the_play_mix_alone():
    from game_simulation_engine.scoring.scoring import Scoring

    box, pbp = _defense_box_and_pbp()
    scoring = Scoring(box, pbp=pbp, defense_events=False)
    shifts = scoring.defense(3, before="2026-12-01")
    assert "tov" not in shifts
    posterior = scoring.rate_posterior([10], before="2026-12-01")
    drawn = scoring.draw_rates(posterior, np.random.default_rng(1), defense=shifts)[10]
    assert sum(drawn[name] for name in scoring.mix) == pytest.approx(1.0)


def test_live_default_leaves_defense_events_off():
    from game_simulation_engine.scoring.scoring import Scoring

    box, pbp = _defense_box_and_pbp()
    scoring = Scoring(box, pbp=pbp)
    assert scoring.defense_events is False
    shifts = scoring.defense(3, before="2026-12-01")
    assert "tov" not in shifts
    assert "ft_trip" not in shifts


@pytest.mark.nba_engine
@needs_data
def test_score_time_on_changes_games_and_keeps_seed_and_points():
    pytest.importorskip("xgboost")
    import runtime
    from game_simulation_engine.simulations.simulation import SimulateGame

    payload = _payload(runtime, runs=80)
    original = runtime.SimulateGame

    def on(*args, **kwargs):
        kwargs["score_time"] = True
        return original(*args, **kwargs)

    def off(*args, **kwargs):
        kwargs["score_time"] = False
        kwargs["margin_reversion"] = 0.006
        kwargs["total_reversion"] = 0.003
        return original(*args, **kwargs)

    runtime.SimulateGame = on
    try:
        first = runtime.simulate_game(payload)
        second = runtime.simulate_game(payload)
    finally:
        runtime.SimulateGame = original
    np.testing.assert_array_equal(first["team_score"], second["team_score"])
    away_pts = first["player_stats"][
        :, [i for i, p in enumerate(payload["players"]) if p["team"] == "away"], 0
    ].sum(axis=1)
    home_pts = first["player_stats"][
        :, [i for i, p in enumerate(payload["players"]) if p["team"] == "home"], 0
    ].sum(axis=1)
    np.testing.assert_array_equal(away_pts, first["team_score"][:, 0])
    np.testing.assert_array_equal(home_pts, first["team_score"][:, 1])

    runtime.SimulateGame = off
    try:
        baseline = runtime.simulate_game(payload)
    finally:
        runtime.SimulateGame = original
    assert not np.array_equal(first["team_score"], baseline["team_score"])
    models = runtime.load_state()["models"]
    engine = SimulateGame(
        models["usage"],
        models["scoring"],
        models["assists"],
        models["rebounds"],
        models["minutes"],
    )
    assert engine.score_time is False
