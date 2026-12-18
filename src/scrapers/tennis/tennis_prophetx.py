"""ProphetX tennis scraper — match lines and player props.

Discovers current tennis tournaments, then keeps match moneyline, game spread,
total games, total sets, and player props. First-set markets are not requested.
Snapshots land in ``data/props/prophetx/tennis``. The odds database does not
accept a tennis league yet, so the files are the deliverable.
"""

from __future__ import annotations

import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import requests

try:
    from .paths import ensure_repo_on_path
except ImportError:  # python tennis_prophetx.py from this directory
    from paths import ensure_repo_on_path

_ROOT = str(ensure_repo_on_path(__file__))

from src.scrapers.nba import nba_prophetx as px  # noqa: E402

logger = logging.getLogger(__name__)

TENNIS_SPORT_ID = 5
TOURNAMENTS_PATH = f"/trade/public/api/v1/sports/{TENNIS_SPORT_ID}/tournaments"
_DEFAULT_OUTPUT_DIR = os.path.join(_ROOT, "data", "props", "prophetx", "tennis", "props")
_OUTPUT_TZ = ZoneInfo("America/Los_Angeles")
_MAX_TOURNAMENT_PAGES = 40

GAME_LINE_SUBTYPES = ("moneyline", "spread", "total", "total_sets")
PROP_SUBTYPE_TO_STAT: dict[str, str] = {
    "player_total_aces": "aces",
    "player_aces": "aces",
    "player_total_double_faults": "double_faults",
    "player_double_faults": "double_faults",
    "player_total_games_won": "games_won",
    "player_games_won": "games_won",
}
_PROP_NAME_SUFFIXES = (
    " Total Aces",
    " Total Double Faults",
    " Total Games Won",
    " Aces",
    " Double Faults",
    " Games Won",
)


def output_filename(league: str, now: datetime, *, kind: str) -> str:
    if kind not in ("props", "team"):
        raise ValueError(f"kind must be 'props' or 'team', got {kind!r}")
    stamp = now.astimezone(_OUTPUT_TZ).strftime("%Y-%m-%d_%H%M%S")
    return f"prophetx_{league.strip().lower()}_{stamp}_{kind}.parquet"


def team_output_path(props_path: str) -> str:
    from src.scrapers.snapshot_io import team_snapshot_path

    return str(team_snapshot_path(props_path))


def resolve_props_output_path(*, now: datetime | None = None) -> str:
    when = now or datetime.now(_OUTPUT_TZ)
    env_file = (
        os.environ.get("PROPHETX_TENNIS_OUTPUT", "").strip()
        or os.environ.get("PROPHETX_OUTPUT", "").strip()
    )
    env_dir = (
        os.environ.get("PROPHETX_TENNIS_OUTPUT_DIR", "").strip()
        or os.environ.get("PROPHETX_OUTPUT_DIR", "").strip()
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


def is_match_event(event: dict[str, Any]) -> bool:
    """A match has two competitors. Tournament futures do not."""
    competitors = [
        row for row in (event.get("competitors") or []) if isinstance(row, dict)
    ]
    return len(competitors) == 2


def configured_tournament_ids() -> list[int] | None:
    raw = os.environ.get("PROPHETX_TENNIS_TOURNAMENT_IDS", "").strip()
    if not raw:
        return None
    ids: list[int] = []
    for part in raw.split(","):
        text = part.strip()
        if not text:
            continue
        try:
            ids.append(int(text))
        except ValueError as exc:
            raise ValueError(
                "PROPHETX_TENNIS_TOURNAMENT_IDS must be comma-separated integers"
            ) from exc
    return ids


def iter_tournaments(session: requests.Session) -> list[dict[str, Any]]:
    tournaments: list[dict[str, Any]] = []
    seen: set[int] = set()
    nxt: Any = None
    for _page in range(_MAX_TOURNAMENT_PAGES):
        params = {"next": nxt} if nxt is not None else None
        payload = px.fetch_json(session, TOURNAMENTS_PATH, params=params)
        data = payload.get("data") if isinstance(payload, dict) else None
        rows = data.get("tournaments") if isinstance(data, dict) else None
        if not isinstance(rows, list) or not rows:
            break
        for row in rows:
            if not isinstance(row, dict):
                continue
            try:
                tournament_id = int(row["id"])
            except (KeyError, TypeError, ValueError):
                continue
            if tournament_id in seen:
                continue
            seen.add(tournament_id)
            tournaments.append(row)
        new_next = payload.get("next") if isinstance(payload, dict) else None
        if not new_next or new_next == nxt:
            break
        nxt = new_next
    return tournaments


def fetch_tournament_events(
    session: requests.Session,
    tournament_id: int,
) -> list[dict[str, Any]]:
    path = f"/trade/public/api/v1/tournaments/{tournament_id}/events"
    events: list[dict[str, Any]] = []
    nxt: Any = None
    while True:
        params = {"next": nxt} if nxt is not None else None
        payload = px.fetch_json(session, path, params=params)
        chunk = payload.get("data") if isinstance(payload, dict) else None
        if isinstance(chunk, list):
            events.extend(row for row in chunk if isinstance(row, dict))
        nxt = payload.get("next") if isinstance(payload, dict) else None
        if not nxt or not chunk:
            break
    return [event for event in events if is_match_event(event)]


def fetch_tennis_events(session: requests.Session) -> list[dict[str, Any]]:
    configured = configured_tournament_ids()
    if configured is None:
        tournament_ids = [
            int(row["id"]) for row in iter_tournaments(session) if row.get("id") is not None
        ]
    else:
        tournament_ids = configured
    if not tournament_ids:
        return []

    events: list[dict[str, Any]] = []
    failures: list[str] = []

    def _one(tournament_id: int) -> tuple[int, list[dict[str, Any]]]:
        return tournament_id, fetch_tournament_events(requests.Session(), tournament_id)

    workers = min(8, len(tournament_ids))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_one, tournament_id) for tournament_id in tournament_ids]
        for fut in as_completed(futures):
            try:
                _tournament_id, batch = fut.result()
            except Exception as exc:
                logger.error("ProphetX tennis tournament failed: %s", exc)
                failures.append(str(exc))
                continue
            events.extend(batch)
    if failures and not events:
        raise RuntimeError("ProphetX tennis tournaments failed: " + "; ".join(failures))

    seen: set[int] = set()
    unique: list[dict[str, Any]] = []
    for event in events:
        try:
            event_id = int(event["id"])
        except (KeyError, TypeError, ValueError):
            continue
        if event_id in seen:
            continue
        seen.add(event_id)
        unique.append(event)
    unique = px.pregame_events(unique)
    cap = os.environ.get("PROPHETX_MAX_EVENTS", "").strip()
    if cap.isdigit():
        unique = unique[: int(cap)]
    return unique


def player_name_from_market(market: dict[str, Any]) -> str:
    name = str(market.get("name") or "").strip()
    for suffix in _PROP_NAME_SUFFIXES:
        if name.endswith(suffix):
            return name[: -len(suffix)].strip()
    return name


def _prop_row_from_book(
    market: dict[str, Any],
    book: dict[str, Any],
    *,
    stat: str,
    sub: str,
    is_main: bool,
) -> dict[str, Any] | None:
    over = under = None
    line: float | None = None
    for side in px._sides_from_book(book):
        best = px.best_selection(side)
        if not best:
            continue
        american, stake = px.american_and_stake(best)
        side_name = str(best.get("name") or "").lower()
        payload = {"american": american, "stake": stake}
        if best.get("line") is not None:
            try:
                line = float(best["line"])
            except (TypeError, ValueError):
                pass
        if side_name.startswith("over"):
            over = payload
        elif side_name.startswith("under"):
            under = payload
    if over is None and under is None:
        return None
    return {
        "player": player_name_from_market(market),
        "stat": stat,
        "line": line,
        "over": over,
        "under": under,
        "market_id": market.get("id"),
        "sub_type": sub,
        "is_main": is_main,
    }


def extract_props(markets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for market in markets:
        if not isinstance(market, dict):
            continue
        sub = str(market.get("subType") or "")
        stat = PROP_SUBTYPE_TO_STAT.get(sub)
        if not stat:
            continue
        lines = [ln for ln in (market.get("marketLines") or []) if isinstance(ln, dict)]
        if not lines:
            continue
        favourites = [ln for ln in lines if ln.get("favourite") is True]
        if favourites:
            main_book = favourites[0]
        elif len(lines) == 1:
            main_book = lines[0]
        else:
            main_book = None
        for book in lines:
            row = _prop_row_from_book(
                market,
                book,
                stat=stat,
                sub=sub,
                is_main=book is main_book,
            )
            if row is not None:
                rows.append(row)
    return rows


def _market_subtype(market: dict[str, Any]) -> str:
    return str(market.get("subType") or market.get("type") or "")


def extract_team_markets(markets: list[dict[str, Any]]) -> dict[str, Any]:
    game_lines = [
        market
        for market in markets
        if isinstance(market, dict) and _market_subtype(market) in {"moneyline", "spread", "total"}
    ]
    out = px.extract_team_markets(game_lines)
    set_totals = [
        {**market, "subType": "total"}
        for market in markets
        if isinstance(market, dict) and _market_subtype(market) == "total_sets"
    ]
    rows = px.extract_team_markets(set_totals).get("total")
    if rows:
        out["total_sets"] = rows
    return out


def build_game_snapshots(
    events: list[dict[str, Any]],
    team_market_rows: list[dict[str, Any]],
    prop_market_rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    team_by_id = {
        int(row["eventId"]): row.get("markets") or []
        for row in team_market_rows
        if isinstance(row, dict) and row.get("eventId") is not None
    }
    props_by_id = {
        int(row["eventId"]): row.get("markets") or []
        for row in prop_market_rows
        if isinstance(row, dict) and row.get("eventId") is not None
    }
    props_games: list[dict[str, Any]] = []
    team_games: list[dict[str, Any]] = []
    for event in events:
        base = px.normalize_event(event)
        event_id = base.get("event_id")
        if event_id is None:
            continue
        event_id_int = int(event_id)
        props_games.append({**base, "props": extract_props(props_by_id.get(event_id_int, []))})
        team_games.append(
            {**base, "team_markets": extract_team_markets(team_by_id.get(event_id_int, []))}
        )
    return props_games, team_games


def write_snapshots(
    props_games: list[dict[str, Any]],
    team_games: list[dict[str, Any]],
    *,
    props_path: str,
    tournament_ids: list[int] | None = None,
) -> tuple[str, str]:
    from src.scrapers.snapshot_io import write_snapshot

    fetched_at = datetime.now(_OUTPUT_TZ).isoformat(timespec="seconds")
    base: dict[str, Any] = {
        "source": "prophetx",
        "fetched_at": fetched_at,
        "league": "tennis",
    }
    if tournament_ids:
        base["tournament_ids"] = tournament_ids
    props_payload = {**base, "snapshot_kind": "props", "games": props_games}
    team_payload = {**base, "snapshot_kind": "team", "games": team_games}
    written_props = write_snapshot(props_path, props_payload)
    written_team = write_snapshot(team_output_path(str(written_props)), team_payload)
    return str(written_props), str(written_team)


def _event_tournament_ids(events: list[dict[str, Any]]) -> list[int]:
    ids: list[int] = []
    seen: set[int] = set()
    for event in events:
        tournament = event.get("tournament") if isinstance(event, dict) else None
        raw = tournament.get("id") if isinstance(tournament, dict) else None
        try:
            tournament_id = int(raw)
        except (TypeError, ValueError):
            continue
        if tournament_id in seen:
            continue
        seen.add(tournament_id)
        ids.append(tournament_id)
    return ids


def run() -> int:
    from src.scrapers.stage_report import StageReport, stage_timer

    logging.basicConfig(
        level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO),
        format="[%(levelname)-8s] %(name)s: %(message)s",
    )
    report = StageReport(book="prophetx", league="tennis")
    session = requests.Session()
    try:
        with stage_timer(report, "download"):
            events = fetch_tennis_events(session)
            event_ids = [int(event["id"]) for event in events if event.get("id") is not None]
            team_rows = px.fetch_markets_for_events(
                session,
                event_ids,
                market_sub_types=",".join(GAME_LINE_SUBTYPES),
            )
            prop_rows = px.fetch_markets_for_events(
                session,
                event_ids,
                market_sub_types=",".join(PROP_SUBTYPE_TO_STAT),
            )
        with stage_timer(report, "parse"):
            props_games, team_games = build_game_snapshots(events, team_rows, prop_rows)
            props_path = resolve_props_output_path()
            props_path, team_path = write_snapshots(
                props_games,
                team_games,
                props_path=props_path,
                tournament_ids=_event_tournament_ids(events),
            )
    except Exception as exc:
        report.mark_json(ok=False)
        report.error = str(exc)
        logger.error("ProphetX scrape failed: %s", exc)
        return report.log_and_exit_code()

    n_props = sum(len(game.get("props") or []) for game in props_games)
    n_team = sum(len(game.get("team_markets") or {}) for game in team_games)
    report.mark_json(ok=True, rows=n_props + n_team)
    try:
        from datetime import datetime, timezone

        from src.odds.load_snapshots import (
            load_prophetx_props_snapshot,
            load_prophetx_team_snapshot,
        )

        when = datetime.now(timezone.utc)
        n = load_prophetx_props_snapshot(props_games, league="tennis", scraped_at=when)
        load_prophetx_team_snapshot(team_games, league="tennis", scraped_at=when)
        report.mark_db(ok=True, rows=n)
    except Exception as exc:
        report.mark_db(ok=False, rows=0)
        logger.error("ProphetX tennis ingest failed (snapshot kept): %s", exc)
    logger.info(
        "Wrote ProphetX snapshots: props_games=%s team_games=%s props=%s team=%s",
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
