"""Nightly cache of official NBA advanced season stats."""

import json

import pytest

from app.domains.betting import season_log_cache as cache


@pytest.fixture
def job(monkeypatch, tmp_path):
    from app.jobs import refresh_nba_advanced

    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(cache, "season_label", lambda league: "1998-99")
    monkeypatch.setattr(refresh_nba_advanced.time, "sleep", lambda seconds: None)
    return refresh_nba_advanced


def test_refresh_backfills_history_and_only_repulls_recent_seasons(job, monkeypatch, tmp_path):
    calls = []

    def fetch(season):
        calls.append(season)
        return [{"PLAYER_ID": 2544, "PLAYER_NAME": "LeBron James", "GP": 10, "OFF_RATING": 112.7}]

    monkeypatch.setattr(job, "fetch_season", fetch)
    assert job.refresh() is True
    assert calls == ["1998-99", "1997-98", "1996-97"]

    calls.clear()
    assert job.refresh() is True
    assert calls == ["1998-99", "1997-98"]
    saved = json.loads((tmp_path / "nba_advanced_seasons.json").read_text())
    assert set(saved["seasons"]) == {"1998-99", "1997-98", "1996-97"}
    assert saved["seasons"]["1996-97"][0]["OFF_RATING"] == 112.7


@pytest.mark.parametrize("failure", ["error", "empty"])
def test_failed_refresh_keeps_previous_season_data(job, monkeypatch, tmp_path, failure):
    path = tmp_path / "nba_advanced_seasons.json"
    original = {
        "seasons": {
            "1998-99": [{"PLAYER_NAME": "A", "GP": 5}],
            "1997-98": [{"PLAYER_NAME": "A", "GP": 8}],
            "1996-97": [{"PLAYER_NAME": "A", "GP": 9}],
        }
    }
    path.write_text(json.dumps(original))

    def fetch(season):
        if season == "1998-99":
            if failure == "error":
                raise TimeoutError("NBA unavailable")
            return []
        return [{"PLAYER_NAME": "A", "GP": 8}]

    monkeypatch.setattr(job, "fetch_season", fetch)
    assert job.refresh() is False
    assert json.loads(path.read_text()) == original
