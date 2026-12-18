"""Kalshi tennis scraper — match lines and player props.

Writes the same two snapshots as the other exchange books: one props file and
one team file under ``data/props/kalshi/tennis``. Futures, rankings, and
set-by-set markets are not requested. Quotes are the executable ask, converted
to American odds.

ATP, WTA, Challenger, and ITF singles and doubles are included. The odds
database does not accept a tennis league yet, so the snapshot files are the
deliverable.
"""

from __future__ import annotations

import argparse
import logging
import os
from datetime import datetime
from typing import Any

import requests

try:
    from .paths import ensure_repo_on_path
except ImportError:  # python tennis_kalshi.py from this directory
    from paths import ensure_repo_on_path

_ROOT = str(ensure_repo_on_path(__file__))

from src.scrapers.nba import nba_kalshi as nba  # noqa: E402

logger = logging.getLogger(__name__)

_DEFAULT_OUTPUT_DIR = os.path.join(_ROOT, "data", "props", "kalshi", "tennis", "props")

# Full-match lines, then player props. Set winner and tournament futures stay out.
TEAM_SERIES: dict[str, str] = {
    "KXATPMATCH": "moneyline",
    "KXWTAMATCH": "moneyline",
    "KXATPCHALLENGERMATCH": "moneyline",
    "KXWTACHALLENGERMATCH": "moneyline",
    "KXITFMATCH": "moneyline",
    "KXITFWMATCH": "moneyline",
    "KXATPDOUBLES": "moneyline",
    "KXWTADOUBLES": "moneyline",
    "KXATPCHALLENGERDOUBLES": "moneyline",
    "KXITFDOUBLES": "moneyline",
    "KXITFWDOUBLES": "moneyline",
    "KXATPGSPREAD": "spread",
    "KXATPGAMESPREAD": "spread",
    "KXATPGTOTAL": "total",
    "KXATPGAMETOTAL": "total",
    "KXWTAGTOTAL": "total",
    "KXATPSSPREAD": "set_spread",
    "KXATPTOTALSETS": "total_sets",
}
PROP_SERIES: dict[str, str] = {
    "KXATPACES": "aces",
    "KXWTAACES": "aces",
}
MONEYLINE_SERIES = [ticker for ticker, kind in TEAM_SERIES.items() if kind == "moneyline"]


def line_series() -> list[str]:
    """Series tickers that are match lines or player prop lines."""
    return list(TEAM_SERIES) + list(PROP_SERIES)


def resolve_props_output_path(*, now: datetime | None = None, out: str | None = None) -> str:
    return nba.resolve_props_output_path(
        now=now,
        out=out,
        league="tennis",
        default_dir=_DEFAULT_OUTPUT_DIR,
        output_env="KALSHI_TENNIS_OUTPUT",
        output_dir_env="KALSHI_TENNIS_OUTPUT_DIR",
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
        moneyline_series=MONEYLINE_SERIES,
    )


def write_snapshots(
    props_games: list[dict[str, Any]],
    team_games: list[dict[str, Any]],
    *,
    props_path: str,
) -> tuple[str, str]:
    from src.scrapers.snapshot_io import write_snapshot

    fetched_at = datetime.now(nba._OUTPUT_TZ).isoformat(timespec="seconds")
    base = {"source": "kalshi", "fetched_at": fetched_at, "league": "tennis"}
    props_payload = {**base, "snapshot_kind": "props", "games": props_games}
    team_payload = {**base, "snapshot_kind": "team", "games": team_games}
    written_props = write_snapshot(props_path, props_payload)
    written_team = write_snapshot(nba.team_output_path(str(written_props)), team_payload)
    return str(written_props), str(written_team)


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
    report = StageReport(book="kalshi", league="tennis")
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
            from datetime import datetime, timezone

            from src.odds.ingest import publish_kalshi_snapshots

            publish_kalshi_snapshots(
                props_games,
                team_games,
                league="tennis",
                fetched_at=datetime.now(timezone.utc),
            )
    except Exception as exc:
        report.mark_json(ok=False)
        report.error = str(exc)
        logger.error("Kalshi scrape failed: %s", exc)
        return report.log_and_exit_code()

    n_props = sum(len(game.get("props") or []) for game in props_games)
    n_team = sum(len(game.get("team_markets") or {}) for game in team_games)
    report.mark_json(ok=True, rows=n_props + n_team)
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
    parser = argparse.ArgumentParser(description="Kalshi tennis match lines and player props")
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
