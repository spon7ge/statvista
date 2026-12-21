"""Underdog tennis scraper — player props and full-match lines.

The pick'em feed is player props. Moneylines, spreads, and totals come from
the prediction-markets board when Underdog lists them. Set-by-set props are
dropped. Snapshots land in ``data/props/underdogs/tennis``. The odds database
does not accept a tennis league yet, so the files are the deliverable.
"""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime
from typing import Any

try:
    from .paths import ensure_repo_on_path
except ImportError:  # python tennis_underdog.py from this directory
    from paths import ensure_repo_on_path

_ROOT = str(ensure_repo_on_path(__file__))

from src.scrapers.nba import nba_underdog as ud  # noqa: E402

logger = logging.getLogger(__name__)

SPORT_ID = "TENNIS"
_DEFAULT_OUTPUT_DIR = os.path.join(_ROOT, "data", "props", "underdogs", "tennis", "props")
_PERIOD_PROP = re.compile(
    r"(^period_\d+_)|(\b[1-5](?:st|nd|rd|th)\s+set\b)|(\bset\s+[1-5]\b)",
    re.IGNORECASE,
)
# Tennis totals are quoted in games. "points" stays so a generic total still maps.
TEAM_MARKETS = {
    "moneyline": "moneyline",
    "spread": "spread",
    "points": "total",
    "games": "total",
    "total_games": "total",
}


def is_full_match_prop(stat_name: str) -> bool:
    """True for a match prop. Set-by-set props are period markets."""
    return _PERIOD_PROP.search(stat_name or "") is None


def keep_picks(picks: list[ud.Pick]) -> list[ud.Pick]:
    return [pick for pick in picks if is_full_match_prop(pick.stat_name)]


def resolve_props_output_path(*, now: datetime | None = None) -> str:
    when = now or datetime.now(ud._OUTPUT_TZ)
    filename = when.strftime("underdog_tennis_%Y-%m-%d_%H%M%S.parquet")
    env_file = (
        os.environ.get("UNDERDOG_TENNIS_OUTPUT", "").strip()
        or os.environ.get("UNDERDOG_OUTPUT", "").strip()
    )
    if env_file:
        expanded = os.path.expanduser(env_file)
        if expanded.lower().endswith((".json", ".parquet")) and not os.path.isdir(expanded):
            from src.scrapers.snapshot_io import parquet_path

            return str(parquet_path(expanded))
        os.makedirs(expanded, exist_ok=True)
        return os.path.join(expanded, filename)
    env_dir = (
        os.environ.get("UNDERDOG_TENNIS_OUTPUT_DIR", "").strip()
        or os.environ.get("UNDERDOG_OUTPUT_DIR", "").strip()
    )
    directory = os.path.expanduser(env_dir) if env_dir else _DEFAULT_OUTPUT_DIR
    os.makedirs(directory, exist_ok=True)
    return os.path.join(directory, filename)


def save_picks(
    picks: list[ud.Pick],
    path: str,
    team_lines: list[Any] | None = None,
) -> tuple[str, str]:
    """Write props and team lines the same way the other Underdog scrapers do."""
    from src.scrapers.snapshot_io import write_props_and_team

    lines = list(team_lines or [])
    props = ud.ExportData(picks=[pick.to_dict() for pick in picks]).to_dict()
    props["game_lines"] = []
    team = {
        "source": props["source"],
        "fetched_at": props["fetched_at"],
        "count": 0,
        "picks": [],
        "game_lines": [line.to_dict() for line in lines],
    }
    written_props, written_team = write_props_and_team(path, props, team)
    return str(written_props), str(written_team)


def run() -> int:
    from src.scrapers.stage_report import StageReport, stage_timer
    from src.scrapers.underdog_team_lines import (
        extract_team_lines,
        fetch_team_lines_payload,
    )

    logging.basicConfig(
        level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO),
        format="[%(levelname)-8s] %(name)s: %(message)s",
    )
    report = StageReport(book="underdog", league="tennis")
    allow = frozenset({SPORT_ID})
    try:
        config = ud.load_config()
        url = os.environ.get("UNDERDOG_URL", "").strip() or config.get("ud_pickem_url")
        headers = config.get("headers", {})
        with stage_timer(report, "download"):
            payload = ud.fetch_underdogfantasy(url, headers)
            team_payload = fetch_team_lines_payload(url, headers, allow)
        with stage_timer(report, "parse"):
            picks = keep_picks(ud.extract_picks(payload, allow))
            team_lines = extract_team_lines(team_payload, allow, markets=TEAM_MARKETS)
            props_path, team_path = save_picks(
                picks, resolve_props_output_path(), team_lines
            )
    except Exception as exc:
        report.mark_json(ok=False)
        report.error = str(exc)
        logger.error("Underdog scrape failed: %s", exc)
        return report.log_and_exit_code()

    report.mark_json(ok=True, rows=len(picks) + len(team_lines))
    try:
        from datetime import datetime, timezone

        from src.odds.load_snapshots import load_underdog_snapshot

        n = load_underdog_snapshot(
            [row.to_dict() for row in picks],
            league="tennis",
            scraped_at=datetime.now(timezone.utc),
        )
        from src.odds.ingest import publish_team_lines

        publish_team_lines(
            "tennis",
            "underdog",
            [line.to_dict() for line in team_lines],
            fetched_at=datetime.now(timezone.utc),
        )
        report.mark_db(ok=True, rows=n)
    except Exception as exc:
        report.mark_db(ok=False, rows=0)
        logger.error("Underdog tennis ingest failed (snapshot kept): %s", exc)
    logger.info(
        "Wrote Underdog snapshots: picks=%s team_lines=%s props=%s team=%s",
        len(picks),
        len(team_lines),
        props_path,
        team_path,
    )
    return report.log_and_exit_code()


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
