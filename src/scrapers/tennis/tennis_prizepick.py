"""PrizePicks tennis scraper — player props and full-match lines.

Props come from league id 5. Game lines come from the public sport page when
PrizePicks publishes one. Set-by-set props are dropped. Snapshots land in ``data/props/prizepicks/tennis``. The same rows are
published to the tennis odds board when ingest is enabled.
"""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime
from typing import Any

try:
    from .paths import ensure_repo_on_path
except ImportError:  # python tennis_prizepick.py from this directory
    from paths import ensure_repo_on_path

_ROOT = str(ensure_repo_on_path(__file__))

from src.scrapers.nfl import nfl_prizepick as pp  # noqa: E402

logger = logging.getLogger(__name__)

LEAGUE_NAME = "TENNIS"
LEAGUE_ID = 5
_DEFAULT_OUTPUT_DIR = os.path.join(_ROOT, "data", "props", "prizepicks", "tennis", "props")
_PERIOD_PROP = re.compile(
    r"(^period_\d+_)|(\b[1-5](?:st|nd|rd|th)\s+set\b)|(\bset\s+[1-5]\b)",
    re.IGNORECASE,
)


def is_full_match_prop(stat_type: str) -> bool:
    """True for a match prop. Set-by-set props are period markets."""
    return _PERIOD_PROP.search(stat_type or "") is None


def league_id() -> int:
    raw = os.environ.get("PRIZEPICKS_TENNIS_LEAGUE_ID", "").strip()
    if not raw:
        return LEAGUE_ID
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError("PRIZEPICKS_TENNIS_LEAGUE_ID must be an integer") from exc


def keep_projections(rows: list[pp.Projection]) -> list[pp.Projection]:
    return [row for row in rows if is_full_match_prop(row.stat_type)]


def resolve_props_output_path(*, now: datetime | None = None) -> str:
    when = now or datetime.now(pp._OUTPUT_TZ)
    filename = when.strftime("prizepicks_tennis_%Y-%m-%d_%H%M%S.parquet")
    env_file = (
        os.environ.get("PRIZEPICKS_TENNIS_OUTPUT", "").strip()
        or os.environ.get("PRIZEPICKS_OUTPUT", "").strip()
    )
    if env_file:
        expanded = os.path.expanduser(env_file)
        if expanded.lower().endswith((".json", ".parquet")) and not os.path.isdir(expanded):
            from src.scrapers.snapshot_io import parquet_path

            return str(parquet_path(expanded))
        os.makedirs(expanded, exist_ok=True)
        return os.path.join(expanded, filename)
    env_dir = (
        os.environ.get("PRIZEPICKS_TENNIS_OUTPUT_DIR", "").strip()
        or os.environ.get("PRIZEPICKS_OUTPUT_DIR", "").strip()
    )
    directory = os.path.expanduser(env_dir) if env_dir else _DEFAULT_OUTPUT_DIR
    os.makedirs(directory, exist_ok=True)
    return os.path.join(directory, filename)


def save_projections(
    projections: list[pp.Projection],
    path: str,
    team_lines: list[Any] | None,
) -> tuple[str, str]:
    """Write the prop snapshot and a sibling team file, without a tennis DB upsert."""
    from src.scrapers.snapshot_io import write_props_and_team

    export = pp.ExportData(
        league=LEAGUE_NAME,
        projections=[row.to_dict() for row in projections],
    ).to_dict()
    props = dict(export)
    props["game_lines"] = []
    team = {
        "source": export.get("source"),
        "league": export.get("league"),
        "fetched_at": export.get("fetched_at"),
        "raw_snapshot": export.get("raw_snapshot"),
        "count": 0,
        "projections": [],
        "game_lines": [line.to_dict() for line in (team_lines or [])],
    }
    written_props, written_team = write_props_and_team(path, props, team)
    return str(written_props), str(written_team)


def run() -> int:
    from src.scrapers.prizepicks_team_lines import fetch_team_lines
    from src.scrapers.stage_report import StageReport, stage_timer

    logging.basicConfig(
        level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO),
        format="[%(levelname)-8s] %(name)s: %(message)s",
    )
    report = StageReport(book="prizepick", league="tennis")
    try:
        with stage_timer(report, "download"):
            payloads = pp.fetch_projections_payloads(((LEAGUE_NAME, league_id()),))
            team_lines = fetch_team_lines(LEAGUE_NAME)
        with stage_timer(report, "parse"):
            projections = keep_projections(pp.extract_projections_from_payloads(payloads))
            props_path, team_path = save_projections(
                projections,
                resolve_props_output_path(),
                team_lines,
            )
    except Exception as exc:
        report.mark_json(ok=False)
        report.error = str(exc)
        logger.error("PrizePicks scrape failed: %s", exc)
        return report.log_and_exit_code()

    report.mark_json(ok=True, rows=len(projections) + len(team_lines))
    try:
        from datetime import timezone

        from src.odds.load_snapshots import load_prizepicks_snapshot

        n = load_prizepicks_snapshot(
            [row.to_dict() for row in projections],
            league="tennis",
            scraped_at=datetime.now(timezone.utc),
        )
        from src.odds.ingest import publish_team_lines

        publish_team_lines(
            "tennis",
            "prizepicks",
            [line.to_dict() for line in team_lines],
            fetched_at=datetime.now(timezone.utc),
        )
        report.mark_db(ok=True, rows=n)
    except Exception as exc:
        report.mark_db(ok=False, rows=0)
        logger.error("PrizePicks tennis ingest failed (snapshot kept): %s", exc)
    logger.info(
        "Wrote PrizePicks snapshots: projections=%s team_lines=%s props=%s team=%s",
        len(projections),
        len(team_lines),
        props_path,
        team_path,
    )
    return report.log_and_exit_code()


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
