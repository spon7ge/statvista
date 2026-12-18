"""The player index matches a full scan and rebuilds when the file stamp changes."""

from __future__ import annotations

import resource
import time

from app.domains.betting import season_log_cache as cache
from app.domains.betting.season_log_index import (
    build_player_index,
    cached_player_index,
    clear_player_index_cache,
)
from app.domains.nba.prop_board_form import h2h_rate, hit_rates


def _row(name: str, date: str, pts: int, season: str = "Regular Season") -> dict:
    return {
        "PLAYER_NAME": name,
        "GAME_DATE": date,
        "SEASON_TYPE": season,
        "MIN": 30,
        "PTS": pts,
        "MATCHUP": "DAL vs. LAL",
    }


def _legacy_player_base(logs: dict, player_name: str) -> list[dict]:
    key_name = player_name
    matched = [
        row
        for row in logs.get("player_base") or []
        if row.get("PLAYER_NAME") == key_name
    ]
    competitive = [row for row in matched if row.get("SEASON_TYPE") != "Pre Season"]
    return competitive or matched


def test_hit_rates_match_a_full_scan():
    logs = {
        "player_base": [
            _row("Luka Doncic", "2026-01-02", 20),
            _row("Kyrie Irving", "2026-01-03", 40),
            _row("Luka Doncic", "2026-01-10", 35),
            _row("Luka Doncic", "2026-01-04", 10, "Pre Season"),
            _row("Luka Doncic", "2026-01-08", 28, "Playoffs"),
            _row("Luka Doncic", "2026-01-06", 22),
        ],
        "player_base_prev": [
            _row("Luka Doncic", "2025-04-01", 33, "Regular Season"),
            _row("Luka Doncic", "2025-04-02", 5, "Playoffs"),
        ],
    }
    indexed = cache.player_base_splits(logs, "Luka Doncic")
    scanned = _legacy_player_base(logs, "Luka Doncic")
    assert {id(row) for row in indexed} == {id(row) for row in scanned}
    assert hit_rates("points", "over", 24.5, indexed) == hit_rates(
        "points", "over", 24.5, scanned
    )
    versus = cache.h2h_splits(logs, "Luka Doncic")
    assert h2h_rate("points", "over", 24.5, versus, "LAL") == 50
    assert [row["PTS"] for row in indexed] == [35, 28, 22, 20]


def test_index_holds_the_original_rows_newest_first():
    older = _row("A", "2026-01-01", 1)
    newer = _row("A", "2026-02-01", 2)
    index = build_player_index([older, newer])
    assert index["a"][0] is newer
    assert index["a"][1] is older


def test_index_rebuilds_when_fetched_at_changes():
    clear_player_index_cache()
    rows = [_row("A", "2026-01-01", 1)]
    first = cached_player_index(rows, league="nba", bucket="player_base", fetched_at=1.0)
    again = cached_player_index(rows, league="nba", bucket="player_base", fetched_at=1.0)
    assert again is first
    rows.append(_row("A", "2026-02-01", 9))
    rebuilt = cached_player_index(rows, league="nba", bucket="player_base", fetched_at=2.0)
    assert rebuilt is not first
    assert [row["PTS"] for row in rebuilt["a"]] == [9, 1]


def test_large_index_builds_quickly(capsys):
    rows = [
        _row(f"Player {i % 500}", f"2026-01-{(i % 28) + 1:02d}", i % 40)
        for i in range(25_000)
    ]
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    started = time.perf_counter()
    index = build_player_index(rows)
    elapsed = time.perf_counter() - started
    after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(f"season_log_index rows=25000 seconds={elapsed:.3f} rss_before={before} rss_after={after} growth={after - before}")
    captured = capsys.readouterr()
    assert "rss_before=" in captured.out
    assert elapsed < 1.5
    assert sum(len(group) for group in index.values()) == 25_000
