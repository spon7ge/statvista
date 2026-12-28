"""Re-pull NBA and WNBA season logs into the JSON cache.

From the repo root:

    PYTHONPATH=backend:. python -m app.jobs.refresh_season_logs --league all

WNBA is always included. Whether the league is in season is not a local fact
(it would take another schedule pull), and an empty player-base result keeps
the last good file, which is what the offseason needs.

stats.nba.com often blocks cloud and datacenter IPs. Run this on your own
machine, or in Docker on that machine. A blocked pull must not replace a
good cache.
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path
from typing import Any

from app.domains.betting import season_log_cache as cache
from app.domains.betting import season_log_fetch as fetch
from app.jobs.build_season_ranks import write_ranks_for_league

logger = logging.getLogger(__name__)

LEAGUES = ("nba", "wnba")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Refresh NBA and WNBA season game logs")
    parser.add_argument("--league", default="all", choices=(*LEAGUES, "all"))
    parser.add_argument(
        "--force-prev",
        action="store_true",
        help="Re-pull last season even when its file already matches that season",
    )
    args = parser.parse_args(argv)
    selected = LEAGUES if args.league == "all" else (args.league,)
    failed = False
    # The pause is between calls to stats.nba.com, not between leagues.
    pause_before = False
    for league in selected:
        code, pause_before = refresh_league(
            league, force_prev=args.force_prev, pause_before=pause_before
        )
        if code != 0:
            failed = True
        elif league == "nba":
            from app.jobs import refresh_nba_advanced

            if not refresh_nba_advanced.refresh():
                failed = True
    return 1 if failed else 0


def refresh_league(
    league: str, *, force_prev: bool = False, pause_before: bool = False
) -> tuple[int, bool]:
    if league not in LEAGUES:
        raise ValueError(f"league must be nba or wnba, got: {league}")
    started = time.perf_counter()
    season = cache.season_label(league)
    previous = cache.previous_season_label(league)
    league_id = None if league == "nba" else "10"
    current_path = cache.CACHE_DIR / f"{league}.json"
    prev_path = cache.CACHE_DIR / f"{league}_prev.json"
    existing = _read_payload(current_path)
    # Captured before a prev rewrite so a failed pull can still copy the old rows.
    prev_snapshot = _read_payload(prev_path)
    logs: dict[str, list[dict[str, Any]]] = {
        key: [] for _kind, _measure, key in fetch.DATASETS
    }
    player_base_ok = True

    for season_type in fetch.SEASON_TYPES:
        if not player_base_ok:
            break
        for kind, measure, key in fetch.DATASETS:
            rows = _pull(
                league,
                kind,
                measure,
                key,
                season,
                season_type,
                league_id,
                pause_before=pause_before,
            )
            pause_before = True
            if rows is None:
                # A failed player-base slice means the file we would write is
                # missing games we may already have. Stop. Further calls would
                # only hit a host that is already failing.
                if key == "player_base":
                    player_base_ok = False
                    break
                continue
            if (
                key == "player_base"
                and not rows
                and _had_rows(existing, "player_base", season_type)
                and not _empty_slice_is_expected(existing, season, season_type)
            ):
                logger.warning(
                    "season log empty league=%s dataset=%s season_type=%s",
                    league,
                    key,
                    season_type,
                )
                player_base_ok = False
                break
            for row in rows:
                logs[key].append({**row, "SEASON_TYPE": season_type})

    if (
        player_base_ok
        and _stored_season(existing) not in (None, season)
        and not logs["player_base"]
        and any(
            _had_rows(existing, "player_base", season_type)
            for season_type in fetch.SEASON_TYPES
        )
    ):
        # A brand-new season that came back empty is not a reason to delete
        # last season's file. An empty playoff slice alone is not this case:
        # regular-season rows would already be in logs["player_base"].
        for season_type in fetch.SEASON_TYPES:
            if _had_rows(existing, "player_base", season_type):
                logger.warning(
                    "season log empty league=%s dataset=%s season_type=%s",
                    league,
                    "player_base",
                    season_type,
                )
        player_base_ok = False

    prev_rows, prev_status, pause_before = _refresh_prev(
        league,
        previous,
        league_id,
        prev_path,
        existing_current=existing,
        force_prev=force_prev,
        pause_before=pause_before,
    )
    wrote = False
    if player_base_ok:
        # The reader prefers {league}_prev.json. This copy covers a file that
        # was written before that file existed, and a prev pull that failed.
        logs["player_base_prev"] = _rows_for_reader(
            prev_status, prev_rows, existing, prev_snapshot
        )
        cache.write_json_atomic(
            current_path,
            {
                "version": cache.CACHE_VERSION,
                "fetched_at": time.time(),
                "season": season,
                "logs": logs,
            },
        )
        wrote = True
    ranks_failed = False
    if wrote:
        try:
            ranks_failed = not write_ranks_for_league(league)
        except Exception as exc:
            logger.warning("season ranks write failed league=%s: %s", league, exc)
            ranks_failed = True
    logger.info(
        "season logs league=%s season=%s player_base=%s player_adv=%s "
        "team_base=%s team_adv=%s prev=%s secs=%.1f wrote=%d",
        league,
        season,
        len(logs["player_base"]),
        len(logs["player_adv"]),
        len(logs["team_base"]),
        len(logs["team_adv"]),
        prev_status,
        time.perf_counter() - started,
        int(wrote),
    )
    if not player_base_ok or prev_status == "failed" or ranks_failed:
        return 1, pause_before
    return 0, pause_before


def _refresh_prev(
    league: str,
    previous: str,
    league_id: str | None,
    path: Path,
    *,
    existing_current: dict[str, Any] | None,
    force_prev: bool,
    pause_before: bool,
) -> tuple[list[dict[str, Any]] | None, str, bool]:
    existing = _read_payload(path)
    if not force_prev and isinstance(existing, dict) and existing.get("season") == previous:
        return _dataset_rows(existing, "player_base_prev"), "skipped", pause_before
    rows: list[dict[str, Any]] = []
    for index, season_type in enumerate(fetch.PREV_SEASON_TYPES):
        pulled = _pull(
            league,
            "player",
            "Base",
            "player_base_prev",
            previous,
            season_type,
            league_id,
            pause_before=pause_before or index > 0,
        )
        pause_before = True
        if pulled is None:
            return None, "failed", pause_before
        # Today's rows live in {league}.json, not the prev file. An empty
        # pull must not replace them and then skip every later night.
        had_rows = _had_rows(existing, "player_base_prev", season_type) or _had_rows(
            existing_current, "player_base_prev", season_type
        )
        if not pulled and had_rows:
            logger.warning(
                "season log empty league=%s dataset=%s season_type=%s",
                league,
                "player_base_prev",
                season_type,
            )
            return None, "failed", pause_before
        for row in pulled:
            rows.append({**row, "SEASON_TYPE": season_type})
    if not rows:
        return None, "failed", pause_before
    cache.write_json_atomic(
        path,
        {
            "version": cache.CACHE_VERSION,
            "fetched_at": time.time(),
            "season": previous,
            "logs": {"player_base_prev": rows},
        },
    )
    return rows, "fetched", pause_before


def _stored_season(payload: dict[str, Any] | None) -> str | None:
    if not isinstance(payload, dict):
        return None
    season = payload.get("season")
    return season if isinstance(season, str) else None


def _empty_slice_is_expected(
    existing: dict[str, Any] | None, season: str, season_type: str
) -> bool:
    """A new season has no playoffs yet. A legacy file has no season label.

    An empty playoff or preseason slice must not throw away a regular season
    that did come back. An empty regular season, or an empty slice of the
    same labeled season, still keeps the old file.
    """
    stored = _stored_season(existing)
    if stored is not None and stored != season:
        return True
    return stored is None and season_type != "Regular Season"


def _dataset_rows(payload: dict[str, Any] | None, dataset: str) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    logs = payload.get("logs")
    if not isinstance(logs, dict):
        return []
    rows = logs.get(dataset)
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def _rows_for_reader(
    prev_status: str,
    prev_rows: list[dict[str, Any]] | None,
    existing_current: dict[str, Any] | None,
    prev_snapshot: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    if prev_status == "fetched":
        return prev_rows or []
    if prev_status == "skipped":
        return prev_rows or _dataset_rows(existing_current, "player_base_prev")
    kept = _dataset_rows(existing_current, "player_base_prev")
    return kept or _dataset_rows(prev_snapshot, "player_base_prev")


def _pull(
    league: str,
    kind: str,
    measure: str,
    dataset: str,
    season: str,
    season_type: str,
    league_id: str | None,
    *,
    pause_before: bool,
) -> list[dict[str, Any]] | None:
    if pause_before:
        time.sleep(fetch.PAUSE_SECONDS)
    try:
        return fetch.fetch_logs_retrying(kind, measure, season, season_type, league_id)
    except Exception as exc:
        logger.warning(
            "season log fetch failed league=%s dataset=%s season_type=%s: %s",
            league,
            dataset,
            season_type,
            exc,
        )
        return None


def _read_payload(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("season log cache read failed %s: %s", path, exc)
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def _had_rows(payload: dict[str, Any] | None, dataset: str, season_type: str) -> bool:
    if not isinstance(payload, dict):
        return False
    logs = payload.get("logs")
    if not isinstance(logs, dict):
        return False
    rows = logs.get(dataset)
    if not isinstance(rows, list):
        return False
    return any(
        isinstance(row, dict) and row.get("SEASON_TYPE") == season_type for row in rows
    )


if __name__ == "__main__":
    raise SystemExit(main())
