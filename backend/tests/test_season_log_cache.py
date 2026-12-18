"""Season-log reads for prop boards and player pages. No network."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import pytest

from app.domains.betting import season_log_cache as cache
from app.domains.wnba.prop_board_form import h2h_rate, hit_rates

_LOG_KEYS = (
    "player_base",
    "player_adv",
    "team_base",
    "team_adv",
    "player_base_prev",
)


def _row(name: str, date: str, pts: float, matchup: str = "LVA vs. TOR") -> dict:
    return {
        "PLAYER_NAME": name,
        "GAME_DATE": date,
        "MATCHUP": matchup,
        "MIN": 30,
        "PTS": pts,
        "REB": 5,
        "AST": 4,
        "FG3M": 1,
        "SEASON_TYPE": "Regular Season",
    }


def _write(directory: Path, name: str, logs: dict, fetched_at: float | None = None) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": cache.CACHE_VERSION,
        "fetched_at": time.time() if fetched_at is None else fetched_at,
        "logs": logs,
    }
    (directory / name).write_text(json.dumps(payload))


def _forbid_fetch(monkeypatch) -> list:
    calls: list = []

    def boom(*args, **kwargs):
        calls.append(args)
        raise AssertionError("request path must not fetch season logs")

    monkeypatch.setattr(
        "app.domains.betting.season_log_fetch.fetch_logs_frame",
        boom,
    )
    # The old reader called the name on this module. Patch it while it exists.
    if hasattr(cache, "fetch_logs_frame"):
        monkeypatch.setattr(cache, "fetch_logs_frame", boom)
    return calls


@pytest.mark.asyncio
async def test_page_paths_read_files_and_never_fetch(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    stale = time.time() - 48 * 60 * 60
    _write(tmp_path, "nba.json", {"player_base": [_row("Cooper Flagg", "2026-11-01", 24)]}, stale)
    _write(tmp_path, "wnba.json", {"player_base": [_row("A'ja Wilson", "2026-09-01", 22)]}, stale)
    calls = _forbid_fetch(monkeypatch)

    from app.domains.betting.basketball_advanced_stats import (
        load_player_advanced,
        load_team_advanced,
    )
    from app.domains.nba.prop_board import _attach_game_logs as nba_attach
    from app.domains.wnba.prop_board import _attach_game_logs as wnba_attach

    nba_ctx: dict = {}
    assert await nba_attach(nba_ctx, {"flagg": "Cooper Flagg"}, set()) is False
    assert nba_ctx["flagg"]["splits"][0]["PTS"] == 24
    wnba_ctx: dict = {}
    assert await wnba_attach(wnba_ctx, {"aja": "A'ja Wilson"}, set()) is False
    assert wnba_ctx["aja"]["splits"][0]["PTS"] == 22
    assert load_player_advanced("nba") == {}
    assert load_team_advanced("wnba") == {}
    assert calls == []


@pytest.mark.asyncio
async def test_load_season_logs_feeds_hit_rates_from_the_file(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    calls = _forbid_fetch(monkeypatch)
    playoff = _row("A'ja Wilson", "2026-10-10", 28, "LVA vs. ATL")
    playoff["SEASON_TYPE"] = "Playoffs"
    _write(
        tmp_path,
        "wnba.json",
        {
            "player_base": [
                _row("A'ja Wilson", "2026-09-01", 20),
                _row("A'ja Wilson", "2026-09-03", 22),
                _row("A'ja Wilson", "2026-09-05", 18),
                _row("A'ja Wilson", "2026-09-07", 30),
                _row("A'ja Wilson", "2026-09-09", 12),
                playoff,
            ]
        },
    )

    logs = await cache.load_season_logs("wnba")
    splits = cache.player_base_splits(logs, "A'ja Wilson")
    # Newest five: 28, 12, 30, 18, 22 → three overs.
    assert hit_rates("points", "over", 19.5, splits) == (60, 67, 67)
    assert calls == []


@pytest.mark.asyncio
async def test_missing_files_return_empty_lists_with_the_same_keys(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    calls = _forbid_fetch(monkeypatch)

    loaded = await cache.load_season_logs("nba")
    cached = cache.read_cached_logs("wnba")

    assert calls == []
    assert set(loaded) == set(_LOG_KEYS)
    assert set(cached) == set(_LOG_KEYS)
    assert all(loaded[key] == [] for key in _LOG_KEYS)
    assert all(cached[key] == [] for key in _LOG_KEYS)
    status = cache.season_logs_status("nba")
    assert status["fetched_at"] is None
    assert status["age_hours"] is None
    assert status["rows"] == {key: 0 for key in _LOG_KEYS}


@pytest.mark.asyncio
async def test_prev_file_merges_into_the_same_shape(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    current = _row("A'ja Wilson", "2026-10-10", 30, "LVA vs. ATL")
    previous = _row("A'ja Wilson", "2025-09-12", 22, "LVA @ ATL")
    embedded = _row("A'ja Wilson", "2025-09-01", 1, "LVA vs. ATL")
    _write(tmp_path, "nba.json", {"player_base": [current], "player_base_prev": [embedded]})
    _write(tmp_path, "nba_prev.json", {"player_base_prev": [previous]})

    logs = await cache.load_season_logs("nba")

    assert set(logs) == set(_LOG_KEYS)
    assert logs["player_adv"] == []
    assert logs["team_base"] == []
    assert logs["team_adv"] == []
    assert [row["PTS"] for row in logs["player_base"]] == [30]
    # The dedicated file wins. The copy inside nba.json is only a fallback.
    assert [row["PTS"] for row in logs["player_base_prev"]] == [22]
    assert sorted(row["PTS"] for row in cache.h2h_splits(logs, "A'ja Wilson")) == [22, 30]
    assert cache.read_cached_logs("nba")["player_base_prev"][0]["PTS"] == 22


@pytest.mark.asyncio
async def test_embedded_prev_rows_remain_when_the_prev_file_is_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    previous = _row("A'ja Wilson", "2025-09-12", 22, "LVA @ ATL")
    _write(tmp_path, "wnba.json", {"player_base_prev": [previous]})

    logs = await cache.load_season_logs("wnba")

    assert [row["PTS"] for row in logs["player_base_prev"]] == [22]


@pytest.mark.asyncio
async def test_memo_reloads_when_the_file_mtime_changes(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    _write(tmp_path, "nba.json", {"player_base": [_row("Cooper Flagg", "2026-11-01", 10)]})
    reads: list[str] = []
    real_read = Path.read_text

    def spy(self, *args, **kwargs):
        if self.parent == tmp_path:
            reads.append(self.name)
        return real_read(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", spy)

    first = await cache.load_season_logs("nba")
    assert first["player_base"][0]["PTS"] == 10
    after_first = len(reads)
    assert after_first >= 1

    second = await cache.load_season_logs("nba")
    assert second["player_base"][0]["PTS"] == 10
    assert len(reads) == after_first

    _write(tmp_path, "nba.json", {"player_base": [_row("Cooper Flagg", "2026-11-02", 40)]})
    third = await cache.load_season_logs("nba")
    assert third["player_base"][0]["PTS"] == 40
    assert len(reads) > after_first


@pytest.mark.asyncio
async def test_stale_file_warns_at_most_once_an_hour(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    _forbid_fetch(monkeypatch)
    now = {"t": 1_700_000_000.0}
    monkeypatch.setattr(cache.time, "time", lambda: now["t"])
    just_under = now["t"] - 36 * 60 * 60
    _write(tmp_path, "nba.json", {"player_base": [_row("Cooper Flagg", "2026-11-01", 10)]}, just_under)

    caplog.set_level(logging.WARNING)
    await cache.load_season_logs("nba")
    assert "season logs stale" not in caplog.text

    _write(
        tmp_path,
        "nba.json",
        {"player_base": [_row("Cooper Flagg", "2026-11-01", 10)]},
        just_under - 1,
    )
    await cache.load_season_logs("nba")
    await cache.load_season_logs("nba")
    assert caplog.text.count("season logs stale") == 1
    assert cache.season_logs_status("nba")["rows"]["player_base"] == 1
    assert cache.season_logs_status("nba")["age_hours"] == pytest.approx((36 * 60 * 60 + 1) / 3600)

    now["t"] += 60 * 60 - 1
    await cache.load_season_logs("nba")
    assert caplog.text.count("season logs stale") == 1
    now["t"] += 1
    await cache.load_season_logs("nba")
    assert caplog.text.count("season logs stale") == 2


@pytest.mark.asyncio
async def test_unknown_league_is_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    with pytest.raises(ValueError):
        await cache.load_season_logs("mlb")
    with pytest.raises(ValueError):
        cache.read_cached_logs("mlb")
    with pytest.raises(ValueError):
        cache.season_logs_status("mlb")


def test_preseason_games_fill_hit_rates_only_before_the_regular_season():
    preseason = {
        "PLAYER_NAME": "Cooper Flagg",
        "GAME_DATE": "2026-10-16T00:00:00",
        "SEASON_TYPE": "Pre Season",
        "MIN": 28,
        "PTS": 18,
    }
    regular = {
        "PLAYER_NAME": "Cooper Flagg",
        "GAME_DATE": "2026-10-24T00:00:00",
        "SEASON_TYPE": "Regular Season",
        "MIN": 32,
        "PTS": 24,
    }
    only_preseason = cache.player_base_splits({"player_base": [preseason]}, "Cooper Flagg")
    assert [row["PTS"] for row in only_preseason] == [18]
    both = cache.player_base_splits(
        {"player_base": [preseason, regular]}, "Cooper Flagg"
    )
    assert [row["PTS"] for row in both] == [24]


def test_h2h_uses_the_last_two_seasons_and_skips_preseason():
    logs = {
        "player_base": [
            _row("A'ja Wilson", "2026-10-10", 30, "LVA vs. ATL"),
            _row("A'ja Wilson", "2026-10-08", 8, "LVA vs. ATL"),
        ],
        "player_base_prev": [
            _row("A'ja Wilson", "2025-09-12", 22, "LVA @ ATL"),
            _row("A'ja Wilson", "2025-06-01", 40, "LVA vs. NYL"),
            _row("A'ja Wilson", "2025-10-01", 0, "LVA vs. ATL"),
        ],
    }
    logs["player_base"][1]["SEASON_TYPE"] = "Pre Season"
    logs["player_base_prev"][2]["SEASON_TYPE"] = "Playoffs"
    recent = cache.player_base_splits(logs, "A'ja Wilson")
    assert [row["PTS"] for row in recent] == [30]
    versus = cache.h2h_splits(logs, "A'ja Wilson")
    assert sorted(row["PTS"] for row in versus) == [22, 30, 40]
    assert h2h_rate("points", "over", 19.5, versus, "ATL") == 100
