"""Weekly NFL cache: every nflverse table, last good files kept on failure."""

from __future__ import annotations

import json
from pathlib import Path

import polars as pl

from app.domains.betting import nfl_log_cache as nfl_cache
from app.domains.betting import nfl_log_fetch as fetch
from app.jobs import refresh_nfl_logs as job


class _Frame:
    def __init__(self, rows: int) -> None:
        self.height = rows
        self._rows = rows

    def write_parquet(self, path: Path) -> None:
        pl.DataFrame({"rows": [self._rows]}).write_parquet(path)


def _install(monkeypatch, tmp_path: Path, rows: dict[str, int] | None = None) -> list[tuple[str, int | None]]:
    monkeypatch.setattr(nfl_cache, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(job, "PAUSE_SECONDS", 0)
    monkeypatch.setattr(fetch, "current_nfl_season", lambda: 2026)
    calls: list[tuple[str, int | None]] = []
    counts = rows or {}

    def pull(spec: fetch.NflDataset, season: int | None) -> _Frame:
        calls.append((spec.name, season))
        if spec.name in counts and counts[spec.name] < 0:
            raise RuntimeError("down")
        return _Frame(counts.get(spec.name, 3))

    monkeypatch.setattr(fetch, "fetch_dataset", pull)
    return calls


def test_refresh_writes_every_table_and_skips_a_matching_previous_season(monkeypatch, tmp_path):
    calls = _install(monkeypatch, tmp_path)

    assert job.main([]) == 0

    seasonal = [spec.name for spec in fetch.DATASETS if spec.seasonal]
    static = [spec.name for spec in fetch.DATASETS if not spec.seasonal]
    current_calls = [name for name, season in calls if season != 2025]
    prev_calls = [name for name, season in calls if season == 2025]
    assert current_calls == [spec.name for spec in fetch.DATASETS]
    assert [name for name, season in calls if season is None] == static
    assert prev_calls == seasonal
    assert set(static).isdisjoint(prev_calls)

    manifest = json.loads((tmp_path / "nfl.json").read_text())
    assert manifest["season"] == 2026
    assert manifest["datasets"]["player_week"] == 3
    assert (tmp_path / "nfl" / "player_week.parquet").is_file()
    assert (tmp_path / "nfl" / "pbp.parquet").is_file()
    assert (tmp_path / "nfl_prev" / "player_week.parquet").is_file()
    assert not (tmp_path / "nfl_prev" / "teams.parquet").exists()

    frame = nfl_cache.load_nfl_table("player_week")
    assert frame.height == 1

    calls.clear()
    assert job.main([]) == 0
    assert [season for _name, season in calls if season == 2025] == []
    assert any(season == 2026 for _name, season in calls)


def test_a_failed_table_keeps_the_previous_files(monkeypatch, tmp_path):
    _install(monkeypatch, tmp_path)
    assert job.main([]) == 0
    before = (tmp_path / "nfl.json").read_text()

    _install(monkeypatch, tmp_path, {"pbp": -1})
    assert job.main([]) == 1
    assert (tmp_path / "nfl.json").read_text() == before
    assert nfl_cache.load_nfl_table("player_week").height == 1


def test_an_empty_table_keeps_the_file_when_that_season_already_had_rows(monkeypatch, tmp_path):
    _install(monkeypatch, tmp_path)
    assert job.main([]) == 0
    before = (tmp_path / "nfl" / "player_week.parquet").read_bytes()

    _install(monkeypatch, tmp_path, {"player_week": 0})
    assert job.main([]) == 1
    assert (tmp_path / "nfl" / "player_week.parquet").read_bytes() == before


def test_a_new_season_accepts_an_empty_postseason(monkeypatch, tmp_path):
    _install(monkeypatch, tmp_path)
    assert job.main([]) == 0
    monkeypatch.setattr(fetch, "current_nfl_season", lambda: 2027)
    _install(monkeypatch, tmp_path, {"player_post": 0})
    monkeypatch.setattr(fetch, "current_nfl_season", lambda: 2027)
    assert job.main(["--force-prev"]) == 0
    manifest = json.loads((tmp_path / "nfl.json").read_text())
    assert manifest["season"] == 2027
    assert manifest["datasets"]["player_post"] == 0


class _NotFound(Exception):
    def __init__(self) -> None:
        super().__init__(
            "Failed to download stats_player_post_2026.parquet: 404 Client Error: Not Found"
        )
        self.response = type("Response", (), {"status_code": 404})()


def test_a_missing_release_is_cached_as_an_empty_table(monkeypatch, tmp_path):
    calls = _install(monkeypatch, tmp_path)

    def pull(spec: fetch.NflDataset, season: int | None) -> _Frame:
        calls.append((spec.name, season))
        if spec.name == "player_post" and season == 2026:
            raise _NotFound()
        return _Frame(3)

    monkeypatch.setattr(fetch, "fetch_dataset", pull)
    assert job.main([]) == 0
    manifest = json.loads((tmp_path / "nfl.json").read_text())
    assert manifest["season"] == 2026
    assert manifest["datasets"]["player_post"] == 0
    assert (tmp_path / "nfl" / "pbp.parquet").is_file()
    assert (tmp_path / "nfl" / "player_post.parquet").is_file()


def test_a_missing_release_keeps_the_file_when_that_season_already_had_rows(monkeypatch, tmp_path):
    _install(monkeypatch, tmp_path)
    assert job.main([]) == 0
    before = (tmp_path / "nfl.json").read_text()

    def pull(spec: fetch.NflDataset, season: int | None) -> _Frame:
        if spec.name == "player_post" and season == 2026:
            raise _NotFound()
        return _Frame(3)

    monkeypatch.setattr(fetch, "fetch_dataset", pull)
    assert job.main([]) == 1
    assert (tmp_path / "nfl.json").read_text() == before


def test_a_dataset_outside_its_published_seasons_is_an_empty_table(monkeypatch, tmp_path):
    _install(monkeypatch, tmp_path)

    def pull(spec: fetch.NflDataset, season: int | None) -> _Frame:
        if spec.name == "participation" and season == 2026:
            raise ValueError("Season must be between 2016 and 2025")
        return _Frame(3)

    monkeypatch.setattr(fetch, "fetch_dataset", pull)
    assert job.main([]) == 0
    manifest = json.loads((tmp_path / "nfl.json").read_text())
    assert manifest["datasets"]["participation"] == 0
    assert (tmp_path / "nfl" / "pbp.parquet").is_file()


def test_status_goes_stale_after_ten_days_not_after_a_night(monkeypatch, tmp_path):
    _install(monkeypatch, tmp_path)
    assert job.main([]) == 0
    status = nfl_cache.nfl_logs_status()
    assert status["rows"]["player_week"] == 3
    assert status["age_hours"] == 0 or status["age_hours"] < 1
    assert nfl_cache.NFL_STALE_AFTER_SECONDS == 10 * 24 * 60 * 60
