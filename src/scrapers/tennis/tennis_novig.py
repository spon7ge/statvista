"""Novig tennis scraper — ATP and WTA match lines and player props.

Event IDs come from ``GET /nbx/v1/trading/{ATP|WTA}/page``. Markets use the
same allowlisted EventMarkets_Query as the other Novig scrapers. Game lines are
match moneyline, game spread, total games, set spread, and total sets. Player
over/unders are props. First-set markets are left out.

Snapshots land in ``data/props/novig/tennis``. The odds database does not
accept a tennis league yet, so the files are the deliverable.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import requests

try:
    from .paths import ensure_repo_on_path
except ImportError:  # python tennis_novig.py from this directory
    from paths import ensure_repo_on_path

_ROOT = str(ensure_repo_on_path(__file__))

from src.scrapers.nba import nba_novig as nv  # noqa: E402

logger = logging.getLogger(__name__)

TOURS = ("ATP", "WTA")
_DEFAULT_OUTPUT_DIR = os.path.join(_ROOT, "data", "props", "novig", "tennis", "props")
_OUTPUT_TZ = ZoneInfo("America/Los_Angeles")

# Full-match lines. First-set markets are period lines and are not kept.
GAME_LINE_TYPES = frozenset({"MONEY", "SPREAD", "TOTAL", "SET_SPREAD", "TOTAL_SETS"})
PROP_TYPE_TO_STAT: dict[str, str] = {
    "ACES": "aces",
    "DOUBLE_FAULTS": "double_faults",
    "GAMES_WON": "games_won",
    "TOTAL_GAMES_WON": "games_won",
}


def trading_page_url(tour: str) -> str:
    return f"{nv.REST_BASE}/trading/{tour.strip().upper()}/page"


def output_filename(league: str, now: datetime, *, kind: str) -> str:
    if kind not in ("props", "team"):
        raise ValueError(f"kind must be 'props' or 'team', got {kind!r}")
    stamp = now.astimezone(_OUTPUT_TZ).strftime("%Y-%m-%d_%H%M%S")
    return f"novig_{league.strip().lower()}_{stamp}_{kind}.parquet"


def team_output_path(props_path: str) -> str:
    from src.scrapers.snapshot_io import team_snapshot_path

    return str(team_snapshot_path(props_path))


def resolve_props_output_path(*, now: datetime | None = None) -> str:
    when = now or datetime.now(_OUTPUT_TZ)
    env_file = (
        os.environ.get("NOVIG_TENNIS_OUTPUT", "").strip()
        or os.environ.get("NOVIG_OUTPUT", "").strip()
    )
    env_dir = (
        os.environ.get("NOVIG_TENNIS_OUTPUT_DIR", "").strip()
        or os.environ.get("NOVIG_OUTPUT_DIR", "").strip()
    )
    name = output_filename("tennis", when, kind="props")
    if env_file:
        expanded = os.path.expanduser(env_file)
        if expanded.lower().endswith((".json", ".parquet")) and not os.path.isdir(expanded):
            from src.scrapers.snapshot_io import parquet_path

            return str(parquet_path(expanded))
        os.makedirs(expanded, exist_ok=True)
        return os.path.join(expanded, name)
    base = env_dir or _DEFAULT_OUTPUT_DIR
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, name)


def _is_prop_type(market_type: str) -> bool:
    if not market_type or market_type in GAME_LINE_TYPES:
        return False
    if market_type.startswith(("FIRST_", "SECOND_", "THIRD_", "FOURTH_", "FIFTH_")):
        return False
    if "SET" in market_type:
        return False
    return True


def prop_types_for(markets: list[dict[str, Any]]) -> dict[str, str]:
    """Named tennis props, plus any other player over/under on the match."""
    mapping = dict(PROP_TYPE_TO_STAT)
    for market in markets:
        if not isinstance(market, dict) or not isinstance(market.get("player"), dict):
            continue
        market_type = str(market.get("type") or "")
        if not _is_prop_type(market_type):
            continue
        mapping.setdefault(market_type, market_type.lower())
    return mapping


def extract_props(markets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    kept = [
        market
        for market in markets
        if isinstance(market, dict) and _is_prop_type(str(market.get("type") or ""))
    ]
    return nv.extract_props(kept, prop_types=prop_types_for(kept))


def extract_team_markets(markets: list[dict[str, Any]]) -> dict[str, Any]:
    main = [
        market
        for market in markets
        if isinstance(market, dict) and market.get("type") in {"MONEY", "SPREAD", "TOTAL"}
    ]
    out = nv.extract_team_markets(main)
    extras = (
        ("SET_SPREAD", "set_spread", "SPREAD", nv.pick_main_spread, nv._spread_rows),
        ("TOTAL_SETS", "total_sets", "TOTAL", nv.pick_main_total, nv._total_rows),
    )
    for raw_type, key, relabel, picker, rows_fn in extras:
        relabeled = [
            {**market, "type": relabel}
            for market in markets
            if isinstance(market, dict) and market.get("type") == raw_type
        ]
        chosen = picker(relabeled)
        if not chosen:
            continue
        rows = rows_fn(chosen)
        if rows:
            out[key] = rows
    return out


def build_game_snapshots(
    events: list[dict[str, Any]],
    markets_by_event_id: dict[str, list[dict[str, Any]]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    props_games: list[dict[str, Any]] = []
    team_games: list[dict[str, Any]] = []
    for event in events:
        base = nv.normalize_event(event)
        event_id = base.get("event_id")
        if event_id is None:
            continue
        markets = markets_by_event_id.get(str(event_id), [])
        props_games.append({**base, "props": extract_props(markets)})
        team_games.append({**base, "team_markets": extract_team_markets(markets)})
    return props_games, team_games


def _payload_base(*, fetched_at: str) -> dict[str, Any]:
    return {
        "source": "novig",
        "fetched_at": fetched_at,
        "league": "tennis",
    }


def write_snapshots(
    props_games: list[dict[str, Any]],
    team_games: list[dict[str, Any]],
    *,
    props_path: str,
) -> tuple[str, str]:
    from src.scrapers.snapshot_io import write_snapshot

    fetched_at = datetime.now(_OUTPUT_TZ).isoformat(timespec="seconds")
    base = _payload_base(fetched_at=fetched_at)
    props_payload = {**base, "snapshot_kind": "props", "games": props_games}
    team_payload = {**base, "snapshot_kind": "team", "games": team_games}
    written_props = write_snapshot(props_path, props_payload)
    written_team = write_snapshot(team_output_path(str(written_props)), team_payload)
    return str(written_props), str(written_team)


def fetch_tour_events(session: requests.Session, tour: str) -> list[dict[str, Any]]:
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            resp = session.get(trading_page_url(tour), headers=nv.DEFAULT_HEADERS, timeout=60)
            if resp.status_code in (429, 500, 502, 503, 504) and attempt + 1 < 3:
                import time

                time.sleep(0.5 * (attempt + 1))
                continue
            resp.raise_for_status()
            return nv.events_from_trading_page(resp.json())
        except (requests.RequestException, ValueError) as exc:
            last_err = exc
            if attempt + 1 >= 3:
                break
            import time

            time.sleep(0.5 * (attempt + 1))
    assert last_err is not None
    raise last_err


def fetch_events(session: requests.Session) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    seen: set[str] = set()
    failures: list[str] = []
    for tour in TOURS:
        try:
            batch = fetch_tour_events(session, tour)
        except Exception as exc:
            logger.error("Novig %s page failed: %s", tour, exc)
            failures.append(tour)
            continue
        for event in batch:
            event_id = str(event.get("id") or "")
            if not event_id or event_id in seen:
                continue
            seen.add(event_id)
            events.append(event)
    if failures and not events:
        raise RuntimeError("Novig tennis pages failed: " + ", ".join(failures))
    events = nv.pregame_events(events)
    cap = nv._max_events_cap()
    if cap is not None:
        events = events[:cap]
    return events


def _fetch_graphql_snapshots(
    session: requests.Session,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    from concurrent.futures import ThreadPoolExecutor, as_completed

    events = fetch_events(session)
    event_ids = [str(event.get("id")) for event in events if event.get("id") is not None]
    markets_by_event_id: dict[str, list[dict[str, Any]]] = {}
    if not event_ids:
        return events, [], []
    workers = min(nv._event_market_workers(), len(event_ids))

    def _one(event_id: str) -> tuple[str, list[dict[str, Any]]]:
        return event_id, nv.fetch_event_markets(requests.Session(), event_id)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_one, event_id) for event_id in event_ids]
        for fut in as_completed(futures):
            event_id, markets = fut.result()
            markets_by_event_id[event_id] = markets
    props_games, team_games = build_game_snapshots(events, markets_by_event_id)
    return events, props_games, team_games


def run() -> int:
    from src.scrapers.stage_report import StageReport, stage_timer

    logging.basicConfig(
        level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO),
        format="[%(levelname)-8s] %(name)s: %(message)s",
    )
    report = StageReport(book="novig", league="tennis")
    session = requests.Session()
    try:
        with stage_timer(report, "download"):
            events, props_games, team_games = _fetch_graphql_snapshots(session)
        with stage_timer(report, "parse"):
            props_path = resolve_props_output_path()
            props_path, team_path = write_snapshots(
                props_games, team_games, props_path=props_path
            )
    except Exception as exc:
        report.mark_json(ok=False)
        report.error = str(exc)
        logger.error("Novig scrape failed: %s", exc)
        return report.log_and_exit_code()

    n_props = sum(len(game.get("props") or []) for game in props_games)
    n_team = sum(len(game.get("team_markets") or {}) for game in team_games)
    if events and n_props == 0 and n_team == 0:
        report.mark_json(ok=False)
        report.error = f"Novig returned {len(events)} tennis events but zero usable quotes"
        logger.error(report.error)
        return report.log_and_exit_code()
    report.mark_json(ok=True, rows=n_props + n_team)
    try:
        from datetime import datetime, timezone

        from src.odds.load_snapshots import load_novig_props_snapshot, load_novig_team_snapshot

        when = datetime.now(timezone.utc)
        n = load_novig_props_snapshot(props_games, league="tennis", scraped_at=when)
        load_novig_team_snapshot(team_games, league="tennis", scraped_at=when)
        report.mark_db(ok=True, rows=n)
    except Exception as exc:
        report.mark_db(ok=False, rows=0)
        logger.error("Novig tennis ingest failed (snapshot kept): %s", exc)
    logger.info(
        "Wrote Novig snapshots: props_games=%s team_games=%s props=%s team=%s",
        len(props_games),
        len(team_games),
        props_path,
        team_path,
    )
    return report.log_and_exit_code()


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
