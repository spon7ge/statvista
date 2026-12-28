"""Ranks built from season logs already on disk. No network."""

from __future__ import annotations

import json
import runpy
import sys

import pytest

from app.domains.betting import season_log_cache as cache
from app.domains.betting import season_log_fetch as fetch
from app.domains.betting.season_ranks import build_ranks
from app.jobs import build_season_ranks as ranks_job
from app.jobs import refresh_season_logs as refresh_job


@pytest.fixture(autouse=True)
def _isolate_advanced_seasons(monkeypatch):
    from app.jobs import refresh_nba_advanced

    monkeypatch.setattr(refresh_nba_advanced, "refresh", lambda: True)


def _player(name: str, game_id: str, **stats) -> dict:
    row = {
        "PLAYER_NAME": name,
        "PLAYER_ID": 1642843,
        "TEAM_ABBREVIATION": "DAL",
        "GAME_ID": game_id,
        "GAME_DATE": "2026-11-01T00:00:00",
        "SEASON_TYPE": "Regular Season",
    }
    row.update(stats)
    return row


def _team(abbrev: str, game_id: str, **stats) -> dict:
    row = {
        "TEAM_ABBREVIATION": abbrev,
        "GAME_ID": game_id,
        "SEASON_TYPE": "Regular Season",
    }
    row.update(stats)
    return row


def _logs(**datasets) -> dict:
    return {
        "version": 2,
        "fetched_at": 100.0,
        "season": "2026-27",
        "logs": datasets,
    }


def test_shooting_percentage_is_makes_over_attempts():
    payload = _logs(
        player_base=[
            _player("A'ja Wilson", "1", FGM=1, FGA=2),
            _player("A'ja Wilson", "2", FGM=9, FGA=10),
        ]
    )
    built = build_ranks(payload, league="wnba")
    assert built["players"]["a'ja wilson"]["fg_pct"] == "83.3"


def test_per_game_average_uses_distinct_games():
    payload = _logs(
        player_base=[
            _player("A'ja Wilson", "1", PTS=10),
            _player("A'ja Wilson", "1", PTS=30),
            _player("A'ja Wilson", "2", PTS=20),
        ]
    )
    player = build_ranks(payload, league="wnba")["players"]["a'ja wilson"]
    assert player["gp"] == 2
    assert player["pts"] == "15.0"


def test_preseason_is_ignored_when_a_competitive_game_exists():
    preseason = _player("A'ja Wilson", "1", PTS=40)
    preseason["SEASON_TYPE"] = "Pre Season"
    regular = _player("A'ja Wilson", "2", PTS=10)
    built = build_ranks(_logs(player_base=[preseason, regular]), league="wnba")
    assert built["players"]["a'ja wilson"]["pts"] == "10.0"


def test_preseason_is_used_when_it_is_the_only_sample():
    preseason = _player("A'ja Wilson", "1", PTS=40)
    preseason["SEASON_TYPE"] = "Pre Season"
    built = build_ranks(_logs(player_base=[preseason]), league="wnba")
    assert built["players"]["a'ja wilson"]["pts"] == "40.0"


def test_turnovers_and_defense_rank_the_lower_number_first():
    payload = _logs(
        player_base=[
            _player("High Turnovers", "1", TOV=4, PTS=10),
            _player("Low Turnovers", "2", TOV=1, PTS=10),
        ],
        team_adv=[
            _team("BOS", "1", DEF_RATING=100, POSS=10),
            _team("LAL", "2", DEF_RATING=120, POSS=10),
        ],
    )
    built = build_ranks(payload, league="nba")
    players = built["players"]
    assert players["low turnovers"]["to_rank"] == 1
    assert players["high turnovers"]["to_rank"] == 2
    assert built["teams"]["BOS"]["def_rtg_rank"] == 1
    assert built["teams"]["LAL"]["def_rtg_rank"] == 2


def test_a_tie_shares_a_rank_and_leaves_a_gap():
    payload = _logs(
        player_base=[
            _player("Tied A", "1", PTS=20),
            _player("Tied B", "2", PTS=20),
            _player("Lower", "3", PTS=5),
        ]
    )
    players = build_ranks(payload, league="nba")["players"]
    assert players["tied a"]["pts_rank"] == 1
    assert players["tied b"]["pts_rank"] == 1
    assert players["lower"]["pts_rank"] == 3


def test_preview_counting_averages_include_makes_attempts_rebounds_and_fouls():
    payload = _logs(
        player_base=[
            _player(
                "A'ja Wilson",
                "1",
                FGM=4,
                FGA=10,
                FG3M=1,
                FG3A=4,
                FTM=3,
                FTA=4,
                OREB=2,
                DREB=6,
                PF=3,
            ),
            _player(
                "A'ja Wilson",
                "2",
                FGM=6,
                FGA=10,
                FG3M=1,
                FG3A=2,
                FTM=1,
                FTA=2,
                OREB=4,
                DREB=8,
                PF=1,
            ),
        ]
    )
    player = build_ranks(payload, league="wnba")["players"]["a'ja wilson"]
    assert player["fgm"] == "5.0"
    assert player["fga"] == "10.0"
    assert player["fg3m"] == "1.0"
    assert player["fg3a"] == "3.0"
    assert player["ftm"] == "2.0"
    assert player["fta"] == "3.0"
    assert player["oreb"] == "3.0"
    assert player["dreb"] == "7.0"
    assert player["pf"] == "2.0"


def test_no_attempts_omits_the_shooting_stat_and_its_rank():
    payload = _logs(player_base=[_player("A'ja Wilson", "1", FGM=0, FGA=0, PTS=10)])
    player = build_ranks(payload, league="wnba")["players"]["a'ja wilson"]
    assert "fg_pct" not in player
    assert "fg_pct_rank" not in player
    assert player["pts"] == "10.0"


def test_espn_tricode_is_stored_as_the_canonical_abbreviation():
    payload = _logs(team_base=[_team("GS", "1", PTS=110)])
    assert "GSW" in build_ranks(payload, league="nba")["teams"]


def test_rebuild_does_not_fetch_and_writes_the_ranks_file(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)

    def boom(*_args, **_kwargs):
        raise AssertionError("rebuild must not fetch season logs")

    monkeypatch.setattr(fetch, "fetch_logs_frame", boom)
    (tmp_path / "nba.json").write_text(
        json.dumps(_logs(player_base=[_player("Cooper Flagg", "1", PTS=19, PLUS_MINUS=2)]))
    )
    assert ranks_job.main(["--league", "nba"]) == 0
    written = json.loads((tmp_path / "nba_ranks.json").read_text())
    assert written["version"] == 1
    assert written["season"] == "2026-27"
    assert written["source_fetched_at"] == 100.0
    player = written["players"]["cooper flagg"]
    assert player["pts"] == "19.0"
    assert player["plus_minus"] == "+2.0"
    assert player["player_id"] == "1642843"
    assert player["team"] == "DAL"


def test_running_the_module_writes_the_ranks_file(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["build_season_ranks", "--league", "nba"])
    (tmp_path / "nba.json").write_text(
        json.dumps(_logs(player_base=[_player("Cooper Flagg", "1", PTS=19)]))
    )
    with pytest.raises(SystemExit) as caught:
        runpy.run_module("app.jobs.build_season_ranks", run_name="__main__")
    assert caught.value.code == 0
    assert (tmp_path / "nba_ranks.json").is_file()


def test_missing_log_file_keeps_the_ranks_file_and_exits_nonzero(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    ranks = tmp_path / "wnba_ranks.json"
    ranks.write_text("keep")
    assert ranks_job.main(["--league", "wnba"]) == 1
    assert ranks.read_text() == "keep"


def test_unknown_league_is_rejected():
    with pytest.raises(ValueError):
        build_ranks(_logs(), league="mlb")


def test_successful_refresh_writes_ranks_and_a_failed_pull_keeps_them(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(cache, "season_label", lambda _league: "2026-27")
    monkeypatch.setattr(cache, "previous_season_label", lambda _league: "2025-26")
    monkeypatch.setattr(fetch.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(refresh_job.time, "sleep", lambda _seconds: None)
    prev = {
        "version": 2,
        "fetched_at": 1.0,
        "season": "2025-26",
        "logs": {"player_base_prev": []},
    }
    (tmp_path / "nba_prev.json").write_text(json.dumps(prev))

    def ok_fetch(*_args, **_kwargs):
        return [_player("Cooper Flagg", "1", PTS=12)]

    monkeypatch.setattr(fetch, "fetch_logs_frame", ok_fetch)
    assert refresh_job.main(["--league", "nba"]) == 0
    ranks_path = tmp_path / "nba_ranks.json"
    assert json.loads(ranks_path.read_text())["players"]["cooper flagg"]["pts"] == "12.0"
    kept = ranks_path.read_bytes()

    def boom(*_args, **_kwargs):
        raise TimeoutError("down")

    monkeypatch.setattr(fetch, "fetch_logs_frame", boom)
    assert refresh_job.main(["--league", "nba"]) == 1
    assert ranks_path.read_bytes() == kept
