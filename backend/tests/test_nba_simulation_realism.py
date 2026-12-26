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
