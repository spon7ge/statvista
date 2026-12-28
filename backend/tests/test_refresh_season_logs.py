"""Nightly NBA/WNBA season-log refresh. No network: fetch_logs_frame is patched."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from app.domains.betting import season_log_cache as cache
from app.domains.betting import season_log_fetch as fetch
from app.jobs import refresh_season_logs as job


@pytest.fixture(autouse=True)
def _isolate_advanced_seasons(monkeypatch):
    from app.jobs import refresh_nba_advanced

    monkeypatch.setattr(refresh_nba_advanced, "refresh", lambda: True)


def _row(name: str = "A'ja Wilson") -> dict:
    return {"PLAYER_NAME": name, "PTS": 20}


def _patch_labels(monkeypatch) -> None:
    monkeypatch.setattr(
        cache,
        "season_label",
        lambda league: "2026-27" if league == "nba" else "2026",
    )
    monkeypatch.setattr(
        cache,
        "previous_season_label",
        lambda league: "2025-26" if league == "nba" else "2025",
    )


def _install_fetch(monkeypatch, tmp_path, responder, *, record_pause: bool = False):
    _patch_labels(monkeypatch)
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    calls: list[tuple] = []

    def fake(kind, measure, season, season_type, league_id, timeout=None):
        calls.append((kind, measure, season, season_type, league_id))
        return responder(kind, measure, season, season_type, league_id)

    monkeypatch.setattr(fetch, "fetch_logs_frame", fake)
    # Retry backoff is asserted on its own. A failing pull must not really wait.
    monkeypatch.setattr(fetch.time, "sleep", lambda _seconds: None)
    pauses: list[float] = []
    if record_pause:
        monkeypatch.setattr(job.time, "sleep", lambda seconds: pauses.append(seconds))
    else:
        monkeypatch.setattr(job.time, "sleep", lambda _seconds: None)
    return calls, pauses


def _seed(path: Path, logs: dict, *, season: str | None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict = {
        "version": cache.CACHE_VERSION,
        "fetched_at": 10.0,
        "logs": logs,
    }
    # A missing season is the file the request path writes today.
    if season is not None:
        payload["season"] = season
    path.write_text(json.dumps(payload))


def _ok_row(kind, measure, season, season_type, league_id):
    return [{"kind": kind, "measure": measure, "season": season}]


def test_refresh_writes_four_datasets_and_stamps_season_type(monkeypatch, tmp_path, caplog):
    caplog.set_level(logging.INFO)
    calls, _pauses = _install_fetch(monkeypatch, tmp_path, _ok_row)

    assert job.main(["--league", "nba"]) == 0

    payload = json.loads((tmp_path / "nba.json").read_text())
    assert payload["version"] == cache.CACHE_VERSION
    assert payload["season"] == "2026-27"
    # Last season stays in this file until the reader merges {league}_prev.json.
    # Otherwise a fresh nightly file hides head-to-head for 24 hours.
    assert set(payload["logs"]) == {
        "player_base",
        "player_adv",
        "team_base",
        "team_adv",
        "player_base_prev",
    }
    for key in ("player_base", "player_adv", "team_base", "team_adv"):
        assert [row["SEASON_TYPE"] for row in payload["logs"][key]] == [
            "Regular Season",
            "Playoffs",
            "Pre Season",
        ], key
    assert [row["SEASON_TYPE"] for row in payload["logs"]["player_base_prev"]] == [
        "Regular Season",
        "Playoffs",
    ]
    assert "wrote=1" in caplog.text
    assert ("player", "Base", "2026-27", "Regular Season", None) in calls
    assert ("team", "Advanced", "2026-27", "Pre Season", None) in calls
    assert ("player", "Base", "2025-26", "Pre Season", None) not in calls
    prev = json.loads((tmp_path / "nba_prev.json").read_text())
    assert prev["season"] == "2025-26"
    assert [row["SEASON_TYPE"] for row in prev["logs"]["player_base_prev"]] == [
        "Regular Season",
        "Playoffs",
    ]
    assert list(tmp_path.glob("*.tmp")) == []
    assert (
        "season logs league=nba season=2026-27 player_base=3 player_adv=3 "
        "team_base=3 team_adv=3 prev=fetched secs="
    ) in caplog.text


def test_nba_calls_omit_league_id(monkeypatch, tmp_path):
    calls, _pauses = _install_fetch(monkeypatch, tmp_path, _ok_row)
    assert job.main(["--league", "nba"]) == 0
    assert calls
    assert all(league_id is None for *_, league_id in calls)


def test_wnba_calls_use_league_id_10(monkeypatch, tmp_path):
    calls, _pauses = _install_fetch(monkeypatch, tmp_path, _ok_row)
    assert job.main(["--league", "wnba"]) == 0
    assert calls
    assert {league_id for *_, league_id in calls} == {"10"}
    assert ("player", "Base", "2026", "Regular Season", "10") in calls


def test_atomic_write_leaves_no_tmp_file(monkeypatch, tmp_path):
    _install_fetch(monkeypatch, tmp_path, _ok_row)
    assert job.main(["--league", "nba"]) == 0
    assert list(tmp_path.rglob("*.tmp")) == []
    assert (tmp_path / "nba.json").is_file()


def test_refresh_pauses_between_calls(monkeypatch, tmp_path):
    calls, pauses = _install_fetch(monkeypatch, tmp_path, _ok_row, record_pause=True)
    assert job.main(["--league", "nba"]) == 0
    # 12 current-season calls plus last season's two player-base pulls.
    assert len(calls) == 14
    assert pauses == [fetch.PAUSE_SECONDS] * (len(calls) - 1)


def test_player_base_failure_keeps_the_file_and_exits_nonzero(
    monkeypatch, tmp_path, caplog
):
    caplog.set_level(logging.WARNING)
    current = tmp_path / "nba.json"
    previous = tmp_path / "nba_prev.json"
    _seed(
        current,
        {
            "player_base": [{**_row("Breanna Stewart"), "SEASON_TYPE": "Regular Season"}],
            "player_adv": [],
            "team_base": [],
            "team_adv": [],
        },
        season="2026-27",
    )
    _seed(previous, {"player_base_prev": [{**_row(), "SEASON_TYPE": "Regular Season"}]}, season="2025-26")
    before_current = current.read_bytes()
    before_prev = previous.read_bytes()

    def boom(*_args):
        raise TimeoutError("stats.nba.com")

    _install_fetch(monkeypatch, tmp_path, boom)

    assert job.main(["--league", "nba"]) != 0
    assert current.read_bytes() == before_current
    assert previous.read_bytes() == before_prev
    assert list(tmp_path.rglob("*.tmp")) == []
    assert "league=nba" in caplog.text
    assert "dataset=player_base" in caplog.text
    assert "season_type=Regular Season" in caplog.text


def test_empty_player_base_keeps_the_file_when_that_season_type_had_rows(
    monkeypatch, tmp_path, caplog
):
    caplog.set_level(logging.WARNING)
    current = tmp_path / "nba.json"
    _seed(
        current,
        {
            "player_base": [{**_row(), "SEASON_TYPE": "Regular Season"}],
            "player_adv": [],
            "team_base": [],
            "team_adv": [],
        },
        season="2026-27",
    )
    _seed(
        tmp_path / "nba_prev.json",
        {"player_base_prev": [{**_row(), "SEASON_TYPE": "Regular Season"}]},
        season="2025-26",
    )
    before = current.read_bytes()

    def responder(kind, measure, season, season_type, league_id):
        if kind == "player" and measure == "Base" and season_type == "Regular Season":
            return []
        return [_row()]

    _install_fetch(monkeypatch, tmp_path, responder)

    assert job.main(["--league", "nba"]) != 0
    assert current.read_bytes() == before
    assert "dataset=player_base" in caplog.text
    assert "season_type=Regular Season" in caplog.text


def test_other_dataset_failure_still_writes(monkeypatch, tmp_path, caplog):
    caplog.set_level(logging.WARNING)

    def responder(kind, measure, season, season_type, league_id):
        if kind == "player" and measure == "Advanced":
            raise TimeoutError("advanced down")
        return [_row("Caitlin Clark")]

    _install_fetch(monkeypatch, tmp_path, responder)
    _seed(
        tmp_path / "nba_prev.json",
        {"player_base_prev": [{**_row(), "SEASON_TYPE": "Regular Season"}]},
        season="2025-26",
    )

    assert job.main(["--league", "nba"]) == 0
    payload = json.loads((tmp_path / "nba.json").read_text())
    assert payload["logs"]["player_base"]
    assert {row["SEASON_TYPE"] for row in payload["logs"]["player_base"]} == {
        "Regular Season",
        "Playoffs",
        "Pre Season",
    }
    assert payload["logs"]["player_adv"] == []
    assert "dataset=player_adv" in caplog.text
    assert "league=nba" in caplog.text


def test_prev_is_fetched_when_missing(monkeypatch, tmp_path, caplog):
    caplog.set_level(logging.INFO)
    calls, _pauses = _install_fetch(monkeypatch, tmp_path, _ok_row)
    assert job.main(["--league", "nba"]) == 0
    assert ("player", "Base", "2025-26", "Regular Season", None) in calls
    assert ("player", "Base", "2025-26", "Playoffs", None) in calls
    assert "prev=fetched" in caplog.text


def test_prev_is_skipped_when_the_season_label_matches(monkeypatch, tmp_path, caplog):
    caplog.set_level(logging.INFO)
    _seed(
        tmp_path / "nba_prev.json",
        {"player_base_prev": [{**_row(), "SEASON_TYPE": "Regular Season"}]},
        season="2025-26",
    )
    calls, _pauses = _install_fetch(monkeypatch, tmp_path, _ok_row)
    assert job.main(["--league", "nba"]) == 0
    assert all(season != "2025-26" for _k, _m, season, _t, _id in calls)
    assert "prev=skipped" in caplog.text


def test_prev_is_fetched_when_the_season_label_changes(monkeypatch, tmp_path, caplog):
    caplog.set_level(logging.INFO)
    _seed(
        tmp_path / "nba_prev.json",
        {"player_base_prev": [{**_row(), "SEASON_TYPE": "Regular Season"}]},
        season="2024-25",
    )
    calls, _pauses = _install_fetch(monkeypatch, tmp_path, _ok_row)
    assert job.main(["--league", "nba"]) == 0
    assert ("player", "Base", "2025-26", "Regular Season", None) in calls
    assert "prev=fetched" in caplog.text


def test_force_prev_fetches_even_when_the_label_matches(monkeypatch, tmp_path, caplog):
    caplog.set_level(logging.INFO)
    _seed(
        tmp_path / "nba_prev.json",
        {"player_base_prev": [{**_row(), "SEASON_TYPE": "Regular Season"}]},
        season="2025-26",
    )
    calls, _pauses = _install_fetch(monkeypatch, tmp_path, _ok_row)
    assert job.main(["--league", "nba", "--force-prev"]) == 0
    assert ("player", "Base", "2025-26", "Playoffs", None) in calls
    assert "prev=fetched" in caplog.text


def test_cli_rejects_an_unknown_league():
    with pytest.raises(SystemExit) as caught:
        job.main(["--league", "mlb"])
    assert caught.value.code != 0


def test_refresh_pauses_between_leagues(monkeypatch, tmp_path):
    calls, pauses = _install_fetch(monkeypatch, tmp_path, _ok_row, record_pause=True)
    assert job.main(["--league", "all"]) == 0
    assert len(calls) == 28
    assert pauses == [fetch.PAUSE_SECONDS] * (len(calls) - 1)


def _prev_row() -> dict:
    return {
        "PLAYER_NAME": "A'ja Wilson",
        "PTS": 22,
        "MATCHUP": "LVA vs. ATL",
        "SEASON_TYPE": "Regular Season",
    }


def _request_path_logs() -> dict:
    return {
        "player_base": [{**_row("Breanna Stewart"), "SEASON_TYPE": "Regular Season"}],
        "player_adv": [],
        "team_base": [],
        "team_adv": [],
        "player_base_prev": [_prev_row()],
    }


def test_successful_refresh_keeps_last_season_visible_to_head_to_head(
    monkeypatch, tmp_path
):
    _seed(tmp_path / "nba.json", _request_path_logs(), season=None)

    def responder(kind, measure, season, season_type, league_id):
        if season == "2025-26":
            return [
                {
                    "PLAYER_NAME": "A'ja Wilson",
                    "PTS": 30,
                    "MATCHUP": "LVA vs. ATL",
                }
            ]
        return [_row("New Player")]

    _install_fetch(monkeypatch, tmp_path, responder)
    assert job.main(["--league", "nba"]) == 0
    logs = cache.read_cached_logs("nba")
    assert [row["PTS"] for row in cache.h2h_splits(logs, "A'ja Wilson")] == [30]


def test_failed_prev_pull_keeps_the_previous_rows_in_the_current_file(
    monkeypatch, tmp_path
):
    _seed(tmp_path / "nba.json", _request_path_logs(), season=None)

    def responder(kind, measure, season, season_type, league_id):
        if season == "2025-26":
            raise TimeoutError("prev down")
        return [_row("New Player")]

    _install_fetch(monkeypatch, tmp_path, responder)
    assert job.main(["--league", "nba"]) != 0
    logs = cache.read_cached_logs("nba")
    assert [row["PTS"] for row in cache.h2h_splits(logs, "A'ja Wilson")] == [22]
    assert not (tmp_path / "nba_prev.json").exists()


def test_empty_prev_pull_does_not_seal_a_file_when_the_current_file_has_rows(
    monkeypatch, tmp_path,
):
    _seed(tmp_path / "nba.json", _request_path_logs(), season=None)

    def responder(kind, measure, season, season_type, league_id):
        if season == "2025-26":
            return []
        return [_row("New Player")]

    _install_fetch(monkeypatch, tmp_path, responder)
    assert job.main(["--league", "nba"]) != 0
    assert not (tmp_path / "nba_prev.json").exists()
    logs = cache.read_cached_logs("nba")
    assert [row["PTS"] for row in cache.h2h_splits(logs, "A'ja Wilson")] == [22]


def test_new_season_with_rows_replaces_a_file_whose_playoffs_are_empty(
    monkeypatch, tmp_path
):
    current = tmp_path / "nba.json"
    _seed(
        current,
        {
            "player_base": [
                {**_row("Old"), "SEASON_TYPE": "Regular Season"},
                {**_row("Old"), "SEASON_TYPE": "Playoffs"},
            ],
            "player_adv": [],
            "team_base": [],
            "team_adv": [],
        },
        season="2025-26",
    )
    _seed(
        tmp_path / "nba_prev.json",
        {"player_base_prev": [_prev_row()]},
        season="2025-26",
    )

    def responder(kind, measure, season, season_type, league_id):
        if season == "2026-27" and kind == "player" and measure == "Base":
            if season_type == "Regular Season":
                return [_row("New")]
            return []
        return [_row("New")]

    _install_fetch(monkeypatch, tmp_path, responder)
    assert job.main(["--league", "nba"]) == 0
    payload = json.loads(current.read_text())
    assert payload["season"] == "2026-27"
    assert any(row["PLAYER_NAME"] == "New" for row in payload["logs"]["player_base"])


def test_empty_new_season_keeps_the_previous_season_file(monkeypatch, tmp_path):
    current = tmp_path / "nba.json"
    _seed(
        current,
        {
            "player_base": [{**_row("Old"), "SEASON_TYPE": "Regular Season"}],
            "player_adv": [],
            "team_base": [],
            "team_adv": [],
        },
        season="2025-26",
    )
    before = current.read_bytes()

    def responder(kind, measure, season, season_type, league_id):
        if season == "2026-27" and kind == "player" and measure == "Base":
            return []
        return [_row()]

    _install_fetch(monkeypatch, tmp_path, responder)
    assert job.main(["--league", "nba"]) != 0
    assert current.read_bytes() == before


def test_legacy_file_keeps_a_new_regular_season_when_playoffs_are_empty(
    monkeypatch, tmp_path
):
    _seed(
        tmp_path / "nba.json",
        {
            "player_base": [
                {**_row("Old"), "SEASON_TYPE": "Regular Season"},
                {**_row("Old"), "SEASON_TYPE": "Playoffs"},
            ],
            "player_adv": [],
            "team_base": [],
            "team_adv": [],
            "player_base_prev": [_prev_row()],
        },
        season=None,
    )
    _seed(
        tmp_path / "nba_prev.json",
        {"player_base_prev": [_prev_row()]},
        season="2025-26",
    )

    def responder(kind, measure, season, season_type, league_id):
        if season == "2026-27" and kind == "player" and measure == "Base" and season_type != "Regular Season":
            return []
        return [_row("New")]

    _install_fetch(monkeypatch, tmp_path, responder)
    assert job.main(["--league", "nba"]) == 0
    payload = json.loads((tmp_path / "nba.json").read_text())
    assert any(row["PLAYER_NAME"] == "New" for row in payload["logs"]["player_base"])
    assert payload["logs"]["player_base_prev"]


def test_same_season_empty_playoffs_keep_the_file(monkeypatch, tmp_path):
    current = tmp_path / "nba.json"
    _seed(
        current,
        {
            "player_base": [
                {**_row("Old"), "SEASON_TYPE": "Regular Season"},
                {**_row("Old"), "SEASON_TYPE": "Playoffs"},
            ],
            "player_adv": [],
            "team_base": [],
            "team_adv": [],
        },
        season="2026-27",
    )
    _seed(
        tmp_path / "nba_prev.json",
        {"player_base_prev": [_prev_row()]},
        season="2025-26",
    )
    before = current.read_bytes()

    def responder(kind, measure, season, season_type, league_id):
        if (
            season == "2026-27"
            and kind == "player"
            and measure == "Base"
            and season_type == "Playoffs"
        ):
            return []
        return [_row("New")]

    _install_fetch(monkeypatch, tmp_path, responder)
    assert job.main(["--league", "nba"]) != 0
    assert current.read_bytes() == before


def test_atomic_temp_name_is_private_to_this_process(monkeypatch, tmp_path):
    seen: list[str] = []
    original = Path.write_text

    def wrapped(self, text, *args, **kwargs):
        seen.append(self.name)
        return original(self, text, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", wrapped)
    cache.write_json_atomic(tmp_path / "nba.json", {"ok": True})
    assert any(str(__import__("os").getpid()) in name for name in seen)
    assert list(tmp_path.glob("*.tmp")) == []


def test_fetch_retries_three_times_then_raises(monkeypatch):
    attempts = {"n": 0}

    def boom(*_args, **_kwargs):
        attempts["n"] += 1
        raise TimeoutError("stats.nba.com")

    monkeypatch.setattr(fetch, "fetch_logs_frame", boom)
    slept: list[float] = []
    monkeypatch.setattr(fetch.time, "sleep", lambda seconds: slept.append(seconds))

    with pytest.raises(TimeoutError):
        fetch.fetch_logs_retrying("player", "Base", "2026-27", "Regular Season", None)

    assert attempts["n"] == 4
    assert slept == list(fetch.RETRY_BACKOFF_SECONDS)


def test_fetch_returns_rows_on_the_last_attempt(monkeypatch):
    attempts = {"n": 0}

    def flaky(*_args, **_kwargs):
        attempts["n"] += 1
        if attempts["n"] < 4:
            raise TimeoutError("stats.nba.com")
        return [{"PLAYER_NAME": "A"}]

    monkeypatch.setattr(fetch, "fetch_logs_frame", flaky)
    slept: list[float] = []
    monkeypatch.setattr(fetch.time, "sleep", lambda seconds: slept.append(seconds))

    assert fetch.fetch_logs_retrying(
        "player", "Base", "2026-27", "Regular Season", None
    ) == [{"PLAYER_NAME": "A"}]
    assert slept == list(fetch.RETRY_BACKOFF_SECONDS)


def test_fetch_logs_frame_leaves_timeout_at_the_nba_api_default(monkeypatch):
    seen: dict = {}

    class _Frame:
        empty = True

    class _Endpoint:
        def __init__(self, **kwargs):
            seen.update(kwargs)

        def get_data_frames(self):
            return [_Frame()]

    import nba_api.stats.endpoints.playergamelogs as player_logs

    monkeypatch.setattr(player_logs, "PlayerGameLogs", _Endpoint)
    assert fetch.fetch_logs_frame("player", "Base", "2026-27", "Regular Season", None) == []
    assert "timeout" not in seen
    assert "headers" not in seen
    assert seen["season_nullable"] == "2026-27"
    assert "league_id_nullable" not in seen


def test_retrying_passes_a_sixty_second_timeout(monkeypatch):
    seen: dict = {}

    def fake(*_args, **kwargs):
        seen.update(kwargs)
        return []

    monkeypatch.setattr(fetch, "fetch_logs_frame", fake)
    fetch.fetch_logs_retrying("player", "Base", "2026-27", "Regular Season", None)
    assert seen["timeout"] == fetch.REQUEST_TIMEOUT_SECONDS



