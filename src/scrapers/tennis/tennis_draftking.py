"""DraftKings tennis scraper — match lines and player props.

Each tournament is its own event group on the tennis sport page. Match lines are
moneyline, games spread, total games, and set spread. Listed-set and first-set
boards are left out, and grand-slam futures boards are left out.

Snapshots land in ``data/props/draftkings/tennis``. The odds database does not
accept a tennis league yet, so the files are the deliverable.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from typing import Any

try:
    from .paths import ensure_repo_on_path
except ImportError:  # python tennis_draftking.py from this directory
    from paths import ensure_repo_on_path

ensure_repo_on_path(__file__)

from src.scrapers.nba import nba_draftking as dk  # noqa: E402

logger = logging.getLogger(__name__)

SPORT_PAGE = "https://sportsbook.draftkings.com/sports/tennis"
_GROUP_RE = re.compile(
    r'"displayGroupId":6,"eventGroupId":(\d+),"eventGroupName":"([^"]+)","nameIdentifier":"([^"]+)"'
)
_FUTURES = re.compile(
    r"\b(winner|outright|futures|specials|australian open|french open|wimbledon|us open)\b",
    re.IGNORECASE,
)
_PERIOD = re.compile(
    r"\b([1-5](?:st|nd|rd|th)\s+set|set\s+[1-5]|listed set)\b",
    re.IGNORECASE,
)
_MATCH = re.compile(r"\s(?:@|v|vs\.?|at)\s", re.IGNORECASE)
_LINE_KINDS = {
    "moneyline": "moneyline",
    "games spread": "spread",
    "total games": "total",
    "set spread": "set_spread",
}
_PROP_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\baces\b", re.IGNORECASE), "aces"),
    (re.compile(r"double\s*faults?", re.IGNORECASE), "double_faults"),
    (re.compile(r"games?\s+won", re.IGNORECASE), "games_won"),
    (re.compile(r"break\s*points?", re.IGNORECASE), "break_points"),
    (re.compile(r"tie\s*breaks?", re.IGNORECASE), "tie_breaks"),
)
_SIDE_KIND = {"set_spread": "spread", "total_sets": "total"}


@dataclass(frozen=True)
class League:
    group_id: str
    name: str
    slug: str


@dataclass(frozen=True)
class Tab:
    subcategory_id: str
    name: str
    kind: str | None
    stat: str | None
    category: str = ""


DEFAULT_TABS: tuple[Tab, ...] = (
    Tab("6364", "Moneyline", "moneyline", None, "Match Lines"),
    Tab("16089", "Games Spread", "spread", None, "Match Lines"),
    Tab("16090", "Total Games", "total", None, "Match Lines"),
    Tab("11127", "Set Spread", "set_spread", None, "Sets"),
)


def max_leagues() -> int:
    raw = os.environ.get("DK_MAX_LEAGUES", "40").strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"DK_MAX_LEAGUES must be an integer, got {raw!r}") from exc
    if value < 1:
        raise ValueError(f"DK_MAX_LEAGUES must be at least 1, got {value}")
    return value


def discover_leagues(html: str) -> list[League]:
    """Tournament event groups on the tennis sport page. Futures boards are dropped."""
    found: list[League] = []
    seen: set[str] = set()
    for group_id, name, slug in _GROUP_RE.findall(html or ""):
        if group_id in seen:
            continue
        label = slug.replace("-", " ")
        if _FUTURES.search(name) or _FUTURES.search(label):
            continue
        seen.add(group_id)
        found.append(League(group_id, name, slug))
    return found


def line_kind(title: str) -> str | None:
    text = (title or "").strip().lower()
    if not text or _PERIOD.search(text):
        return None
    return _LINE_KINDS.get(text)


def prop_stat(title: str, category: str = "") -> str | None:
    if _PERIOD.search(f"{category} {title}"):
        return None
    for pattern, stat in _PROP_PATTERNS:
        if pattern.search(title) or pattern.search(category):
            return stat
    if "player" in (category or "").lower() and (title or "").strip():
        slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")
        return slug or None
    return None


def tabs_from_nav(nav: dict[str, Any]) -> list[Tab]:
    """Match-line and full-match prop tabs. Set-by-set tabs are dropped."""
    tabs: list[Tab] = []
    seen: set[str] = set()

    def walk(node: dict[str, Any], category: str) -> None:
        title = str(node.get("title") or "")
        params = node.get("parameters") if isinstance(node.get("parameters"), dict) else {}
        next_category = category
        if not params.get("subcategoryId") and title:
            next_category = title
        subcategory_id = str(params.get("subcategoryId") or "")
        if subcategory_id and subcategory_id not in seen:
            kind = line_kind(title)
            stat = None if kind else prop_stat(title, next_category)
            if kind or stat:
                seen.add(subcategory_id)
                tabs.append(
                    Tab(subcategory_id, title, kind, stat, next_category)
                )
        for child in node.get("children") or []:
            if isinstance(child, dict):
                walk(child, next_category)

    walk(nav, "")
    return tabs


def merge_tabs(found: list[Tab]) -> list[Tab]:
    """Keep discovered tabs and add any standard match line the nav omitted."""
    seen = {tab.subcategory_id for tab in found}
    return list(found) + [tab for tab in DEFAULT_TABS if tab.subcategory_id not in seen]


def lines_from_offers(
    offers: list[dict[str, Any]],
    events: dict[str, dk.Event],
    kind: str,
) -> list[dk.GameLine]:
    """One main full-match board per event. First-set labels are dropped."""
    side_kind = _SIDE_KIND.get(kind, kind)
    chosen: dict[str, tuple[float, list[dk.GameLine]]] = {}
    for offer in offers:
        label = str(offer.get("label") or "")
        if _PERIOD.search(label) or not dk.is_offer_open(offer):
            continue
        event = events.get(str(offer.get("eventId") or ""))
        if event is None or not _MATCH.search(event.name or ""):
            continue
        built = dk._game_line_sides(offer, side_kind, event)
        if built is None:
            continue
        rows, score = built
        for row in rows:
            row.market = kind
            row.sport_id = "TENNIS"
        current = chosen.get(event.event_id)
        if current is None or score < current[0]:
            chosen[event.event_id] = (score, rows)
    out: list[dk.GameLine] = []
    for _score, rows in chosen.values():
        out.extend(rows)
    return out


def picks_from_offers(
    offers: list[dict[str, Any]],
    events: dict[str, dk.Event],
    tab: Tab,
    fetched_at: str,
) -> list[dk.Pick]:
    """Full-match player props on one tab."""
    if not tab.stat:
        return []
    picks: list[dk.Pick] = []
    for offer in offers:
        if not dk.is_offer_open(offer) or _PERIOD.search(str(offer.get("label") or "")):
            continue
        event = events.get(str(offer.get("eventId") or ""))
        event_name = event.name if event else ""
        teams = dk.team_names(event_name)
        for outcome in dk._iter_records(offer.get("outcomes")):
            label = str(outcome.get("label") or "")
            choice, stat_value = dk.parse_outcome_selection(label, outcome.get("line"))
            if choice == "exact":
                continue
            participant = str(outcome.get("participant") or "")
            full_name = participant or (str(offer.get("label") or "") if choice else label)
            if not choice:
                choice = "over"
                if stat_value is None:
                    stat_value = 0.5
            if not dk.looks_like_person(full_name, teams):
                continue
            american, decimal, implied = dk.extract_prices(outcome)
            if american is None and decimal is None:
                continue
            picks.append(
                dk.Pick(
                    full_name=full_name,
                    stat_name=tab.stat,
                    stat_value=stat_value,
                    updated_at=fetched_at,
                    choice=choice,
                    american_price=american,
                    decimal_price=decimal,
                    implied_probability=implied,
                    market_name=tab.name,
                    event_name=event_name,
                    start_time=event.start_time if event else None,
                    sport_id="TENNIS",
                )
            )
    return picks


def save_lines(
    picks: list[dk.Pick],
    lines: list[dk.GameLine],
    path: str,
) -> tuple[str, str]:
    return dk.save_picks(picks, path, lines)


def _config() -> dict[str, Any]:
    cfg = dict(dk._DEFAULT_CONFIG)
    cfg["dk_league_page"] = SPORT_PAGE
    return cfg


def _fetch_tab(session: Any, cfg: dict[str, Any], league_id: str, tab: Tab) -> dict[str, Any]:
    url = f"{str(cfg['dk_api_base']).rstrip('/')}/league/leagueSubcategory/v1/markets"
    params = {
        "isBatchable": "false",
        "templateVars": f"{league_id},{tab.subcategory_id}",
        "eventsQuery": (
            f"$filter=leagueId eq '{league_id}' AND "
            f"clientMetadata/Subcategories/any(s: s/Id eq '{tab.subcategory_id}')"
        ),
        "marketsQuery": (
            f"$filter=clientMetadata/subCategoryId eq '{tab.subcategory_id}' "
            f"AND tags/all(t: t ne 'SportcastBetBuilder')"
        ),
        "include": "Events",
        "entity": "events",
    }
    return dk.fetch_json(
        session,
        url,
        params,
        timeout=int(cfg.get("dk_timeout", 30)),
        max_retries=int(cfg.get("dk_max_retries", 3)),
        label=f"{league_id} {tab.name}",
    )


def _league_tabs(session: Any, cfg: dict[str, Any], league: League) -> list[Tab]:
    page = f"https://sportsbook.draftkings.com/leagues/tennis/{league.slug}"
    try:
        html = dk.fetch_text(
            session,
            page,
            timeout=int(cfg.get("dk_timeout", 30)),
            max_retries=int(cfg.get("dk_max_retries", 3)),
            label=f"league {league.slug}",
        )
        return merge_tabs(tabs_from_nav(dk._extract_nav_root(html)))
    except (OSError, ValueError, dk._FETCH_ERRORS) as exc:
        logger.warning("DraftKings tennis nav for %s unavailable (%s); using match lines", league.slug, exc)
        return list(DEFAULT_TABS)


def run() -> int:
    from datetime import datetime, timezone

    from src.scrapers.stage_report import StageReport

    report = StageReport(book="draftking", league="tennis")
    try:
        cfg = _config()
        session = dk.build_session(cfg["headers"])
        html = dk.fetch_text(
            session,
            SPORT_PAGE,
            timeout=int(cfg.get("dk_timeout", 30)),
            max_retries=int(cfg.get("dk_max_retries", 3)),
            label="tennis sport page",
        )
        leagues = discover_leagues(html)[: max_leagues()]
        if not leagues and "eventGroupId" not in html:
            raise RuntimeError("DraftKings tennis sport page had no event groups")
        fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        picks: list[dk.Pick] = []
        lines: list[dk.GameLine] = []
        for league in leagues:
            for tab in _league_tabs(session, cfg, league):
                try:
                    payload = _fetch_tab(session, cfg, league.group_id, tab)
                except dk._FETCH_ERRORS as exc:
                    logger.warning("DraftKings tennis %s %s unavailable (%s)", league.slug, tab.name, exc)
                    continue
                offers, events = dk.payload_to_offers(payload, competition="TENNIS")
                offers, events = dk._without_started_offers(offers, events, payload.get("events"))
                if tab.kind:
                    lines.extend(lines_from_offers(offers, events, tab.kind))
                else:
                    picks.extend(picks_from_offers(offers, events, tab, fetched_at))
        props_path, team_path = save_lines(picks, lines, dk.resolve_output_path("tennis"))
        report.mark_json(ok=True, rows=len(picks) + len(lines))
        try:
            from src.odds.load_snapshots import load_draftkings_snapshot

            n = load_draftkings_snapshot(
                [row.to_dict() for row in picks],
                league="tennis",
                scraped_at=datetime.now(timezone.utc),
            )
            from src.odds.ingest import publish_team_lines

            publish_team_lines(
                "tennis",
                "draftkings",
                [line.to_dict() for line in lines],
                fetched_at=datetime.now(timezone.utc),
            )
            report.mark_db(ok=True, rows=n)
        except Exception as exc:
            report.mark_db(ok=False, rows=0)
            logger.error("DraftKings tennis ingest failed (snapshot kept): %s", exc)
        logger.info(
            "Wrote DraftKings tennis snapshots: picks=%s lines=%s props=%s team=%s",
            len(picks),
            len(lines),
            props_path,
            team_path,
        )
        return report.log_and_exit_code()
    except Exception as exc:
        logger.exception("DraftKings tennis scrape failed")
        report.mark_json(ok=False, rows=0)
        report.error = str(exc)
        return report.log_and_exit_code()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)-8s] %(name)s: %(message)s")
    raise SystemExit(run())


if __name__ == "__main__":
    main()
