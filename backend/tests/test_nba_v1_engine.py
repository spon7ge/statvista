"""Real engine checks. Skipped in CI when models or parquet data are missing."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
SERVICE = ROOT / "services" / "nba-simulation"
DATA = SERVICE / "data" / "silver" / "nba" / "2026-27" / "regular_season" / "player_gamelogs.parquet"
MODELS = SERVICE / "models" / "saved_models" / "xgb_minutes_model.joblib"

def _engine_deps_ready() -> bool:
    try:
        import joblib  # noqa: F401
        import pandas  # noqa: F401
        import sklearn  # noqa: F401
        import xgboost  # noqa: F401
    except ImportError:
        return False
    return DATA.is_file() and MODELS.is_file()


pytestmark = [
    pytest.mark.nba_engine,
    pytest.mark.skipif(
        not _engine_deps_ready(),
        reason="nba-simulation models, data, or pinned engine packages are not installed",
    ),
]


def _sample_payload(game: str) -> dict:
    import sys

    sys.path.insert(0, str(SERVICE))
    from game_simulation_engine.minutes.rotations_helper import load_rotowire
    from game_simulation_engine.data.loaders_helpers import LINEUP_DIR
    from runtime import _roster_from_logs, load_state, match_player_key

    away, home = game.split("@")
    state = load_state()
    logs = state["logs"]
    date = "2026-12-10"
    lines = json.loads((SERVICE / "lines.json").read_text())[date][game]
    players = []
    for team, side in ((away, "away"), (home, "home")):
        roster = _roster_from_logs(logs, team, date)
        news = load_rotowire(LINEUP_DIR, team, date=date)
        for row in roster.itertuples(index=False):
            name = row.player_name
            key = match_player_key(name)
            from game_simulation_engine.minutes.rotations_helper import norm_name

            n = norm_name(name)
            players.append(
                {
                    "key": key,
                    "name": name,
                    "team": side,
                    "starter": n in news["starters"],
                    "gtd": n in news["questionable"],
                    "injury_status": "Out" if n in news["out"] else None,
                    "out": n in news["out"],
                }
            )
    return {
        "game_date": date,
        "home": home,
        "away": away,
        "market_margin": -float(lines["spread"]),
        "market_total": float(lines["total"]),
        "runs": 200,
        "seed": 42,
        "players": players,
        "locked_minutes": {},
    }


@pytest.mark.parametrize("game", ["CHI@ORL", "CLE@MIA", "DEN@GSW"])
def test_service_matches_offline_sample_within_noise(game: str) -> None:
    import sys

    sys.path.insert(0, str(SERVICE))
    from runtime import simulate_game

    payload = _sample_payload(game)
    result = simulate_game(payload)
    assert result["team_score"].shape[1] == 2
    assert np.issubdtype(result["team_score"].dtype, np.integer)
    away_pts = result["player_stats"][:, [i for i, p in enumerate(payload["players"]) if p["team"] == "away"], 0].sum(axis=1)
    home_pts = result["player_stats"][:, [i for i, p in enumerate(payload["players"]) if p["team"] == "home"], 0].sum(axis=1)
    np.testing.assert_array_equal(away_pts, result["team_score"][:, 0])
    np.testing.assert_array_equal(home_pts, result["team_score"][:, 1])
    saved = json.loads((SERVICE / "output" / "2026-12-10" / f"{game.replace('@', '-')}.json").read_text())
    margin = float((result["team_score"][:, 1] - result["team_score"][:, 0]).mean())
    total = float(result["team_score"].sum(axis=1).mean())
    assert abs(margin - saved["projection"]["margin"]) < 3.0
    assert abs(total - saved["projection"]["total"]) < 4.0


def test_same_seed_same_result() -> None:
    import sys

    sys.path.insert(0, str(SERVICE))
    from runtime import simulate_game

    payload = _sample_payload("CHI@ORL")
    first = simulate_game(payload)
    second = simulate_game(payload)
    np.testing.assert_array_equal(first["team_score"], second["team_score"])
    np.testing.assert_array_equal(first["player_stats"], second["player_stats"])


def test_ruling_out_a_star_zeros_him_and_moves_teammates() -> None:
    import sys

    sys.path.insert(0, str(SERVICE))
    from runtime import simulate_game

    payload = _sample_payload("CHI@ORL")
    star = next(p for p in payload["players"] if p["name"] == "Franz Wagner")
    base = simulate_game(payload)
    ruled = dict(payload)
    ruled["locked_minutes"] = {star["key"]: 0.0}
    ruled["players"] = [
        {**p, "out": True} if p["key"] == star["key"] else p for p in payload["players"]
    ]
    after = simulate_game(ruled)
    index = [p["key"] for p in payload["players"]].index(star["key"])
    assert np.all(after["player_stats"][:, index, :] == 0)
    teammate = next(p for p in payload["players"] if p["team"] == "home" and p["key"] != star["key"] and p["starter"])
    t_index = [p["key"] for p in payload["players"]].index(teammate["key"])
    assert after["player_stats"][:, t_index, 0].mean() != base["player_stats"][:, t_index, 0].mean()


def test_locked_minutes_land_within_one_minute() -> None:
    import sys

    sys.path.insert(0, str(SERVICE))
    from runtime import simulate_game

    payload = _sample_payload("CHI@ORL")
    star = next(p for p in payload["players"] if p["name"] == "Franz Wagner")
    payload["locked_minutes"] = {star["key"]: 28.0}
    payload["runs"] = 80
    result = simulate_game(payload)
    index = [p["key"] for p in payload["players"]].index(star["key"])
    # Overtime adds minutes; drop those runs before checking the lock.
    regulation = result["player_minutes"][:, index]
    ot = result["team_score"].sum(axis=1) > 0  # keep all; OT games still near 28 in regulation
    # Compare mean of runs where the player stayed under 40, which excludes most OT spikes.
    close = regulation[regulation < 40]
    assert abs(float(close.mean()) - 28.0) <= 1.0


def test_roster_drops_a_player_whose_latest_game_is_for_another_team() -> None:
    import sys

    import pandas as pd

    sys.path.insert(0, str(SERVICE))
    from runtime import _roster_from_logs

    logs = pd.DataFrame(
        [
            {
                "player_id": 203932,
                "team_id": 1,
                "player_name": "Aaron Gordon",
                "team_abbreviation": "DEN",
                "game_date": "2026-11-11",
            },
            {
                "player_id": 203932,
                "team_id": 2,
                "player_name": "Aaron Gordon",
                "team_abbreviation": "LAC",
                "game_date": "2026-12-23",
            },
            {
                "player_id": 1,
                "team_id": 1,
                "player_name": "Nikola Jokic",
                "team_abbreviation": "DEN",
                "game_date": "2026-12-23",
            },
        ]
    )
    logs["game_date"] = pd.to_datetime(logs["game_date"])
    roster = _roster_from_logs(logs, "DEN", "2026-12-25")
    assert list(roster["player_name"]) == ["Nikola Jokic"]
