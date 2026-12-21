"""FanDuel tennis scraper — match lines and player props.

The tennis sport page is event type 2. Match moneylines, game spreads, total
games, set spreads, and total sets are kept. First-set markets and outright
futures are left out.

Snapshots land in ``data/props/fanduel/tennis``. The odds database does not
accept a tennis league yet, so the files are the deliverable.
"""

from __future__ import annotations

import logging
import re
from typing import Any

try:
    from .paths import ensure_repo_on_path
except ImportError:  # python tennis_fanduel.py from this directory
    from paths import ensure_repo_on_path

ensure_repo_on_path(__file__)

from src.scrapers.nba import nba_fanduel as fd  # noqa: E402

logger = logging.getLogger(__name__)

EVENT_TYPE_ID = "2"
_FUTURES = re.compile(
    r"\b(winner|outright|futures|specials|australian open|french open|wimbledon|us open)\b"
    r"|\b(?:19|20)\d{2}\b",
    re.IGNORECASE,
)
_MATCH = re.compile(r"\s(?:@|v|vs\.?|at)\s", re.IGNORECASE)
_PERIOD = re.compile(
    r"\b([1-5](?:st|nd|rd|th)\s+set|set\s+[1-5]|listed set)\b",
    re.IGNORECASE,
)
_PROP_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\baces\b", re.IGNORECASE), "aces"),
    (re.compile(r"double\s*faults?", re.IGNORECASE), "double_faults"),
    (re.compile(r"games?\s+won", re.IGNORECASE), "games_won"),
    (re.compile(r"break\s*points?", re.IGNORECASE), "break_points"),
    (re.compile(r"tie\s*breaks?", re.IGNORECASE), "tie_breaks"),
)
_SIDE_KIND = {"set_spread": "spread", "total_sets": "total"}


def keep_event(name: str, competition: str = "") -> bool:
    """True for a head-to-head match. Futures and season boards are dropped."""
    text = f"{name} {competition}"
    if _FUTURES.search(text):
        return False
    return bool(_MATCH.search(name or ""))


def market_kind(market_name: str, market_type: str = "") -> str | None:
    """Map a full-match board onto moneyline, spread, total, set spread, or total sets."""
    text = f"{market_name} {market_type}".lower()
    if not text.strip() or _PERIOD.search(text) or "alternate" in text or "team total" in text:
        return None
    if "set spread" in text or "set handicap" in text:
        return "set_spread"
    if "total sets" in text:
        return "total_sets"
    if "total games" in text:
        return "total"
    if "games spread" in text or "game handicap" in text or "match handicap" in text:
        return "spread"
    if "set" in text:
        return None
    if "money" in text or "match betting" in text or market_type.strip().upper() in {
        "MONEY_LINE",
        "MATCH_BETTING",
    }:
        return "moneyline"
    return None


def prop_stat(market_name: str) -> str | None:
    if _PERIOD.search(market_name or "") or market_kind(market_name):
        return None
    for pattern, stat in _PROP_PATTERNS:
        if pattern.search(market_name or ""):
            return stat
    return None


def _player_from_market(market_name: str, stat: str) -> str:
    parts = [part.strip() for part in fd._NAME_SPLIT.split(market_name or "") if part.strip()]
    if len(parts) < 2:
        return ""
    for part in parts:
        if prop_stat(part) != stat and not _PERIOD.search(part):
            if fd.looks_like_person(part, set()):
                return part
    return ""


def lines_from_markets(
    markets: list[dict[str, Any]],
    events: list[fd.Event],
) -> list[fd.GameLine]:
    """Main full-match line per event and market. First-set boards are dropped."""
    by_id = {event.event_id: event for event in events}
    chosen: dict[tuple[str, str], tuple[float, list[fd.GameLine]]] = {}
    for market in fd._iter_records(markets):
        status = str(market.get("marketStatus") or "").upper()
        if status in ("SUSPENDED", "CLOSED", "RESULTED"):
            continue
        kind = market_kind(str(market.get("marketName") or ""), str(market.get("marketType") or ""))
        event = by_id.get(str(market.get("eventId") or ""))
        if kind is None or event is None:
            continue
        built = fd._game_line_sides(market, _SIDE_KIND.get(kind, kind), event)
        if built is None:
            continue
        rows, score = built
        for row in rows:
            row.market = kind
            row.sport_id = "TENNIS"
        key = (event.event_id, kind)
        current = chosen.get(key)
        if current is None or score < current[0]:
            chosen[key] = (score, rows)
    out: list[fd.GameLine] = []
    for _score, rows in chosen.values():
        out.extend(rows)
    return out


def picks_from_markets(
    markets: list[dict[str, Any]],
    event: fd.Event,
    fetched_at: str,
) -> list[fd.Pick]:
    """Full-match player props for one match."""
    teams = fd.team_names(event.name)
    picks: list[fd.Pick] = []
    for market in markets:
        name = str(market.get("marketName") or "")
        stat = prop_stat(name)
        player = _player_from_market(name, stat) if stat else ""
        if not stat or not player or not fd.looks_like_person(player, teams):
            continue
        status = str(market.get("marketStatus") or "").upper()
        if status in ("SUSPENDED", "CLOSED", "RESULTED"):
            continue
        for runner in fd._iter_records(market.get("runners")):
            runner_status = str(runner.get("runnerStatus") or "").upper()
            if runner_status in ("SUSPENDED", "CLOSED", "REMOVED"):
                continue
            choice, stat_value = fd.parse_runner_selection(
                str(runner.get("runnerName") or ""),
                runner.get("handicap"),
            )
            if choice not in ("over", "under"):
                continue
            american, decimal, implied = fd.extract_prices(runner)
            if american is None and decimal is None:
                continue
            picks.append(
                fd.Pick(
                    full_name=player,
                    stat_name=stat,
                    stat_value=stat_value,
                    updated_at=fetched_at,
                    choice=choice,
                    american_price=american,
                    decimal_price=decimal,
                    implied_probability=implied,
                    market_name=name,
                    event_name=event.name,
                    start_time=event.start_time,
                    sport_id="TENNIS",
                )
            )
    return picks


def _config() -> dict[str, Any]:
    cfg = dict(fd._DEFAULT_CONFIG)
    cfg["fd_competition_names"] = []
    cfg["fd_event_tabs"] = [None, "player-props", "player-aces"]
    return cfg


def fetch_sport_page(session: Any, cfg: dict[str, Any]) -> dict[str, Any]:
    params = {
        **fd._BASE_PARAMS,
        "page": "SPORT",
        "eventTypeId": EVENT_TYPE_ID,
        "pbHorizontal": "false",
        "_ak": str(cfg.get("fd_api_key") or ""),
    }
    return fd.fetch_json(
        session,
        f"{fd._api_base(cfg['fd_region'])}/content-managed-page",
        params,
        timeout=int(cfg.get("fd_timeout", 30)),
        max_retries=int(cfg.get("fd_max_retries", 3)),
        label="tennis sport page",
    )


def run() -> int:
    from datetime import datetime, timezone

    from src.scrapers.stage_report import StageReport

    report = StageReport(book="fanduel", league="tennis")
    try:
        cfg = _config()
        session = fd.build_session(cfg["headers"])
        payload = fetch_sport_page(session, cfg)
        events = [
            event
            for event in fd.events_from_page(payload, cfg)
            if keep_event(event.name, event.competition)
        ]
        for event in events:
            event.competition = "TENNIS"
        markets = list(fd._iter_records(fd._dig(payload, "attachments", "markets")))
        fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        picks: list[fd.Pick] = []
        for event in events:
            event_markets, _record = fd.fetch_event_markets(session, cfg, event)
            markets.extend(event_markets)
            picks.extend(picks_from_markets(event_markets, event, fetched_at))
        lines = lines_from_markets(markets, events)
        props_path, team_path = fd.save_picks(picks, fd.resolve_output_path("tennis"), lines)
        report.mark_json(ok=True, rows=len(picks) + len(lines))
        try:
            from src.odds.load_snapshots import load_fanduel_snapshot

            n = load_fanduel_snapshot(
                [row.to_dict() for row in picks],
                league="tennis",
                scraped_at=datetime.now(timezone.utc),
            )
            from src.odds.ingest import publish_team_lines

            publish_team_lines(
                "tennis",
                "fanduel",
                [line.to_dict() for line in lines],
                fetched_at=datetime.now(timezone.utc),
            )
            report.mark_db(ok=True, rows=n)
        except Exception as exc:
            report.mark_db(ok=False, rows=0)
            logger.error("FanDuel tennis ingest failed (snapshot kept): %s", exc)
        logger.info(
            "Wrote FanDuel tennis snapshots: picks=%s lines=%s props=%s team=%s",
            len(picks),
            len(lines),
            props_path,
            team_path,
        )
        return report.log_and_exit_code()
    except Exception as exc:
        logger.exception("FanDuel tennis scrape failed")
        report.mark_json(ok=False, rows=0)
        report.error = str(exc)
        return report.log_and_exit_code()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)-8s] %(name)s: %(message)s")
    raise SystemExit(run())


if __name__ == "__main__":
    main()
