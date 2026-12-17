"""Kalshi NFL scraper — full-game team lines and player props.

Writes the same two snapshots as the other exchange books (Novig, ProphetX):
one props file and one team file. Futures, awards, halves, and protected
lines are not requested. Quotes are the executable ask, converted to American odds.
"""

from __future__ import annotations

import argparse
import logging
import os
from datetime import datetime
from typing import Any

import requests

from src.scrapers.nba import nba_kalshi as nba

logger = logging.getLogger(__name__)

_DEFAULT_OUTPUT_DIR = os.path.join(nba._ROOT, "data", "props", "kalshi", "nfl", "props")

# Full-game team lines, then the player props the other NFL books keep.
TEAM_SERIES: dict[str, str] = {
    "KXNFLGAME": "moneyline",
    "KXNFLSPREAD": "spread",
    "KXNFLTOTAL": "total",
}
PROP_SERIES: dict[str, str] = {
    "KXNFLPASSYDS": "passing_yards",
    "KXNFLPASSTDS": "passing_touchdowns",
    "KXNFLPASSCOMP": "passing_completions",
    "KXNFLPASSATT": "passing_attempts",
    "KXNFLPASSINT": "interceptions",
    "KXNFLRSHYDS": "rushing_yards",
    "KXNFLRSHATT": "rushing_attempts",
    "KXNFLRECYDS": "receiving_yards",
    "KXNFLREC": "receptions",
    "KXNFLRRYDS": "rushing_receiving_yards",
    "KXNFLTD": "touchdowns",
}


def line_series() -> list[str]:
    """Series tickers that are full-game team lines or player prop lines."""
    return list(TEAM_SERIES) + list(PROP_SERIES)


def resolve_props_output_path(*, now: datetime | None = None, out: str | None = None) -> str:
    return nba.resolve_props_output_path(
        now=now,
        out=out,
        league="nfl",
        default_dir=_DEFAULT_OUTPUT_DIR,
        output_env="KALSHI_NFL_OUTPUT",
        output_dir_env="KALSHI_NFL_OUTPUT_DIR",
    )


def build_game_snapshots(
    markets: list[dict[str, Any]],
    *,
    now: datetime | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    return nba.build_game_snapshots(
        markets,
        now=now,
        team_series=TEAM_SERIES,
        prop_series=PROP_SERIES,
        moneyline_series="KXNFLGAME",
    )


def write_snapshots(
    props_games: list[dict[str, Any]],
    team_games: list[dict[str, Any]],
    *,
    props_path: str,
) -> tuple[str, str]:
    return nba.write_snapshots(
        props_games,
        team_games,
        props_path=props_path,
        league="nfl",
    )


def fetch_line_markets(
    session: requests.Session,
    *,
    status: str = "open",
    client: nba.KalshiClient | None = None,
) -> list[dict[str, Any]]:
    return nba.fetch_line_markets(
        session,
        status=status,
        client=client,
        series=line_series(),
    )


def run(*, status: str = "open", max_markets: int = 0, out: str | None = None) -> int:
    from src.scrapers.stage_report import StageReport, stage_timer

    logging.basicConfig(
        level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO),
        format="[%(levelname)-8s] %(name)s: %(message)s",
    )
    report = StageReport(book="kalshi", league="nfl")
    session = requests.Session()
    client = nba._signed_client()
    try:
        with stage_timer(report, "download"):
            markets = fetch_line_markets(session, status=status, client=client)
        if max_markets:
            markets = markets[:max_markets]
        with stage_timer(report, "parse"):
            props_games, team_games = build_game_snapshots(markets)
            props_path = resolve_props_output_path(out=out)
            props_path, team_path = write_snapshots(
                props_games, team_games, props_path=props_path
            )
    except Exception as exc:
        report.mark_json(ok=False)
        report.error = str(exc)
        logger.error("Kalshi scrape failed: %s", exc)
        return report.log_and_exit_code()

    n_props = sum(len(game.get("props") or []) for game in props_games)
    n_team = sum(len(game.get("team_markets") or {}) for game in team_games)
    report.mark_json(ok=True, rows=n_props + n_team)
    # No Kalshi odds-table loader yet. The snapshot files are the deliverable.
    report.mark_db(ok=True, rows=0)
    logger.info(
        "Wrote Kalshi snapshots: props_games=%s team_games=%s props=%s team=%s",
        len(props_games),
        len(team_games),
        props_path,
        team_path,
    )
    return report.log_and_exit_code()


def main() -> None:
    parser = argparse.ArgumentParser(description="Kalshi NFL team lines and player props")
    parser.add_argument(
        "--out",
        default=None,
        help="Props snapshot path or directory (team file is written beside it)",
    )
    parser.add_argument("--max-markets", type=int, default=0, help="0 = no limit")
    parser.add_argument("--status", default="open")
    args = parser.parse_args()
    raise SystemExit(run(status=args.status, max_markets=args.max_markets, out=args.out))


if __name__ == "__main__":
    main()
