
"""
Bovada NBA odds scraper.

Output contract follows the Pinnacle scraper:
  data/props/bovada/nba/props/bovada_nba_{YYYY-MM-DD}_{HHMMSS}_props.parquet
  data/props/bovada/nba/team/bovada_nba_{YYYY-MM-DD}_{HHMMSS}_team.parquet

Each game:
  {
      "event_id": ...,
      "source_url": ...,
      "league": "NBA",
      "start_time": ...,
      "label": ...,
      "participants": [...],
      "props": [...],
      "team_markets": {
          "moneyline": [...],
          "spread": [...],
          "total": [...]
      },
      "other_markets": [...]
  }

Run:
    python nba_bovada.py --once
    python nba_bovada.py --interval 300
    python nba_bovada.py --interval 300 --workers 12 --raw

Environment:
    BOVADA_DOMAIN=bovada.lv
    BOVADA_OUTPUT_DIR=data/props/bovada/nba/props
    BOVADA_WORKERS=12
    BOVADA_TIMEOUT=20
    BOVADA_RETRIES=2
    BOVADA_ODDS_FORMAT=both|decimal|american
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import logging
import os
import re
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import requests

try:
    from curl_cffi import requests as curl_requests
except ImportError:
    curl_requests = None


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

LEAGUE = "nba"
SPORT = "basketball"
OUTPUT_TZ = ZoneInfo("America/Los_Angeles")

DEFAULT_DOMAIN = os.getenv("BOVADA_DOMAIN", "bovada.lv")
DEFAULT_OUTPUT_DIR = os.getenv(
    "BOVADA_OUTPUT_DIR",
    "data/props/bovada/nba/props",
)

DEFAULT_WORKERS = int(os.getenv("BOVADA_WORKERS", "12"))
DEFAULT_TIMEOUT = float(os.getenv("BOVADA_TIMEOUT", "20"))
DEFAULT_RETRIES = int(os.getenv("BOVADA_RETRIES", "2"))

ODDS_FORMAT = os.getenv("BOVADA_ODDS_FORMAT", "both").lower()
if ODDS_FORMAT not in {"both", "decimal", "american"}:
    ODDS_FORMAT = "both"

TEAM_MARKET_TYPES = ("moneyline", "spread", "total")

logger = logging.getLogger("bovada_nba")


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

def make_session():
    """
    Create a session per worker.

    curl_cffi impersonation is optional. Standard requests is used if the
    dependency is not installed.
    """
    if curl_requests is not None:
        session = curl_requests.Session(impersonate="chrome")

    else:
        session = requests.Session()

    session.headers.update({
        "Accept": "application/json, text/plain, */*",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Origin": f"https://www.{DEFAULT_DOMAIN}",
        "Referer": f"https://www.{DEFAULT_DOMAIN}/",
    })

    return session


def request_json(
    session,
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
):
    last_error = None

    for attempt in range(retries + 1):
        try:
            response = session.get(url, timeout=timeout)

            if response.status_code == 429:
                wait = min(2 ** attempt, 10)
                logger.warning("Rate limited; retrying in %ss", wait)
                time.sleep(wait)
                continue

            response.raise_for_status()
            return response.json()

        except Exception as exc:
            last_error = exc

            if attempt < retries:
                time.sleep(min(0.5 * (2 ** attempt), 5))

    raise RuntimeError(
        f"Request failed after {retries + 1} attempts: {url}: {last_error}"
    )


# ---------------------------------------------------------------------------
# Generic parsing helpers
# ---------------------------------------------------------------------------

def first_value(obj: dict, *keys, default=None):
    for key in keys:
        value = obj.get(key)

        if value is not None and value != "":
            return value

    return default


def as_float(value):
    if value is None:
        return None

    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def normalize_american(value):
    """
    Normalize American odds while retaining the sign.

    Bovada responses may encode prices as strings or numbers.
    """
    value = as_float(value)

    if value is None:
        return None

    if abs(value) < 100:
        return None

    if abs(value - round(value)) < 1e-6:
        return int(round(value))

    return value


def american_to_decimal(value):
    value = as_float(value)

    if value is None or value == 0:
        return None

    if value > 0:
        return round(1 + value / 100, 4)

    return round(1 + 100 / abs(value), 4)


def decimal_to_american(value):
    value = as_float(value)

    if value is None or value <= 1:
        return None

    if value >= 2:
        result = (value - 1) * 100
    else:
        result = -100 / (value - 1)

    if abs(result - round(result)) < 1e-6:
        return int(round(result))

    return round(result, 2)


def normalize_price(price: dict) -> dict:
    """
    Extract American and decimal odds from a Bovada price object.

    Price schemas vary. Preserve both representations when available.
    """
    if not isinstance(price, dict):
        price = {"american": price}

    american = normalize_american(first_value(
        price,
        "american",
        "americanOdds",
        "handicap",
        "value",
    ))

    decimal = as_float(first_value(
        price,
        "decimal",
        "decimalOdds",
    ))

    if decimal is None and american is not None:
        decimal = american_to_decimal(american)

    if american is None and decimal is not None:
        american = decimal_to_american(decimal)

    result = {}

    if ODDS_FORMAT in {"both", "american"}:
        result["american"] = american

    if ODDS_FORMAT in {"both", "decimal"}:
        result["decimal"] = decimal

    return result


def get_outcome_price(outcome: dict) -> dict:
    price = first_value(
        outcome,
        "price",
        "odds",
        "displayOdds",
        default={},
    )

    return normalize_price(price)


def get_outcome_label(outcome: dict) -> str:
    return str(first_value(
        outcome,
        "description",
        "label",
        "name",
        "type",
        default="",
    )).strip()


def get_market_label(market: dict, group: dict) -> str:
    return str(first_value(
        market,
        "description",
        "name",
        "marketName",
        "label",
        default=first_value(
            group,
            "description",
            "name",
            "label",
            default="",
        ),
    )).strip()


def get_group_label(group: dict) -> str:
    return str(first_value(
        group,
        "description",
        "name",
        "label",
        default="",
    )).strip()


def extract_market_outcomes(market: dict) -> list[dict]:
    outcomes = first_value(
        market,
        "outcomes",
        "selections",
        "results",
        default=[],
    )

    return outcomes if isinstance(outcomes, list) else []


def extract_groups(event: dict) -> list[dict]:
    groups = first_value(
        event,
        "displayGroups",
        "display_groups",
        "groups",
        default=[],
    )

    return groups if isinstance(groups, list) else []


def extract_markets(group: dict) -> list[dict]:
    markets = first_value(
        group,
        "markets",
        "events",
        default=[],
    )

    return markets if isinstance(markets, list) else []


# ---------------------------------------------------------------------------
# Event discovery
# ---------------------------------------------------------------------------

def coupon_url(domain: str, live: bool = False) -> str:
    url = (
        f"https://www.{domain}/services/sports/event/coupon/events/"
        "A/description/basketball/nba"
    )

    if live:
        url += "?live=true"

    return url


def event_id(event: dict):
    return first_value(event, "id", "eventId", "event_id")


def extract_events(payload: Any) -> list[dict]:
    """
    Flatten Bovada payloads down to event records.

    The coupon endpoint returns a list of league blocks,
    ``{"path": [...], "events": [event, ...]}``. Those blocks have no event
    id. Treating a block as an event makes discovery drop every game.
    """
    if isinstance(payload, list):
        nodes = [item for item in payload if isinstance(item, dict)]

    elif isinstance(payload, dict):
        nodes = None

        for key in ("events", "items", "data", "results"):
            value = payload.get(key)

            if isinstance(value, list):
                nodes = [item for item in value if isinstance(item, dict)]
                break

        if nodes is None:
            return []

    else:
        return []

    events: list[dict] = []

    for node in nodes:
        nested = node.get("events")

        # League blocks carry games under "events" and have no id of their own.
        if event_id(node) is None and isinstance(nested, list):
            events.extend(item for item in nested if isinstance(item, dict))
            continue

        events.append(node)

    return events


def event_link(event: dict) -> str | None:
    link = first_value(event, "link", "url", "eventLink")

    if isinstance(link, dict):
        link = first_value(link, "url", "href", "path")

    if not link:
        return None

    return str(link)


def absolute_event_url(link: str, domain: str) -> str:
    return urljoin(f"https://www.{domain}/", link)


def event_detail_url(link: str, domain: str) -> str:
    """
    JSON for one event.

    The public path on ``link`` 404s. The coupon service used for discovery
    returns the event when that same path is appended.
    """
    path = link if link.startswith("/") else f"/{link}"

    return (
        f"https://www.{domain}/services/sports/event/coupon/events/A/description"
        f"{path}"
    )


def event_start_time(event: dict):
    return first_value(
        event,
        "startTime",
        "start_time",
        "startDate",
        "startDateTime",
    )


def event_label(event: dict) -> str:
    return str(first_value(
        event,
        "description",
        "name",
        "label",
        default="",
    )).strip()


def event_participants(event: dict) -> list[str]:
    competitors = first_value(
        event,
        "competitors",
        "participants",
        "teams",
        default=[],
    )

    names = []

    if isinstance(competitors, list):
        for competitor in competitors:
            if isinstance(competitor, dict):
                name = first_value(
                    competitor,
                    "name",
                    "description",
                    "competitorName",
                )
            else:
                name = competitor

            if name:
                names.append(str(name))

    return names


def fetch_event_detail(
    event: dict,
    *,
    domain: str,
    timeout: float,
    retries: int,
):
    link = event_link(event)

    if not link:
        return event, None, "missing_link"

    url = event_detail_url(link, domain)
    session = make_session()

    try:
        payload = request_json(
            session,
            url,
            timeout=timeout,
            retries=retries,
        )

        # Detail responses use the same coupon block shape as discovery.
        events = extract_events(payload)

        if not events and isinstance(payload, dict) and event_id(payload) is not None:
            events = [payload]

        if not events:
            return event, None, "invalid_detail"

        wanted = event_id(event)
        detail = events[0]

        if wanted is not None:
            for item in events:
                if str(event_id(item)) == str(wanted):
                    detail = item
                    break

        return event, detail, "success"

    except Exception as exc:
        logger.warning(
            "Detail request failed for event %s: %s",
            event_id(event),
            exc,
        )
        return event, None, "detail_error"

    finally:
        session.close()


# ---------------------------------------------------------------------------
# Market classification
# ---------------------------------------------------------------------------

def classify_team_market(label: str) -> str | None:
    text = label.lower().strip()

    # "Total Points - Austin Reaves (LAL)" is a player prop, not a game total.
    if re.search(r"\([^)]+\)\s*$", text):
        return None

    if any(skip in text for skip in ("odd/even", "overtime", "winning margin")):
        return None

    if any(x in text for x in (
        "moneyline",
        "money line",
        "to win",
        "winner",
    )):
        return "moneyline"

    if any(x in text for x in (
        "spread",
        "handicap",
        "point spread",
        "alternate spread",
    )):
        return "spread"

    if any(x in text for x in (
        "total points",
        "game total",
        "over/under",
        "over under",
        "total score",
    )) or text == "total" or text.endswith(" total"):
        return "total"

    return None


def classify_prop_stat(label: str) -> str | None:
    text = label.lower()

    patterns = [
        (r"\bpoints?\b", "points"),
        (r"\brebounds?\b", "rebounds"),
        (r"\bassists?\b", "assists"),
        (r"\bthree[\s-]?pointers?\b|\b3[\s-]?pointers?\b", "three_pointers"),
        (r"\bsteals?\b", "steals"),
        (r"\bblocks?\b|\bblocked shots?\b", "blocks"),
        (r"\bturnovers?\b", "turnovers"),
        (r"\bpoints?\s*\+\s*rebounds?\s*\+\s*assists?\b", "points_rebounds_assists"),
        (r"\bpoints?\s*\+\s*rebounds?\b", "points_rebounds"),
        (r"\bpoints?\s*\+\s*assists?\b", "points_assists"),
        (r"\brebounds?\s*\+\s*assists?\b", "rebounds_assists"),
    ]

    # Check combination stats before individual stats.
    for pattern, stat in reversed(patterns):
        if re.search(pattern, text):
            return stat

    return None


def extract_player_name(market: dict, outcomes: list[dict]) -> str | None:
    player = first_value(
        market,
        "player",
        "playerName",
        "participantName",
    )

    if isinstance(player, dict):
        player = first_value(player, "name", "description")

    if player:
        return str(player).strip()

    for outcome in outcomes:
        candidate = first_value(
            outcome,
            "participant",
            "player",
            "participantName",
            "playerName",
        )

        if isinstance(candidate, dict):
            candidate = first_value(candidate, "name", "description")

        if candidate:
            return str(candidate).strip()

    # Some Bovada descriptions include the player name in the market label.
    label = str(first_value(
        market,
        "description",
        "name",
        "marketName",
        default="",
    ))

    named = re.search(
        r"(?i)^(?:total\s+)?"
        r"(?:points|rebounds|assists|steals|blocks|three[\s-]?pointers?|3[\s-]?pointers?)"
        r"\s*-\s*(.+?)(?:\s*\([^)]+\))?$",
        label.strip(),
    )
    if named:
        return named.group(1).strip()

    match = re.search(
        r"(?i)(?:total\s+)?(?:points|rebounds|assists|steals|blocks)"
        r"\s+(?:by\s+)?(.+)$",
        label,
    )

    if match:
        return match.group(1).strip()

    return None


def extract_line(outcome: dict, market: dict):
    value = first_value(
        outcome,
        "price",
        "handicap",
        "points",
        "line",
        default=None,
    )

    if isinstance(value, dict):
        value = first_value(
            value,
            "handicap",
            "points",
            "line",
            "value",
        )

    if value is None:
        value = first_value(
            market,
            "handicap",
            "points",
            "line",
        )

    return as_float(value)


def infer_over_under(label: str) -> str | None:
    text = label.lower()

    if re.search(r"\bover\b|\bmore than\b", text):
        return "over"

    if re.search(r"\bunder\b|\bless than\b", text):
        return "under"

    return None


def parse_player_prop(
    market: dict,
    label: str,
    outcomes: list[dict],
) -> list[dict]:
    stat = classify_prop_stat(label)

    if not stat:
        return []

    player = extract_player_name(market, outcomes)

    if not player:
        return []

    grouped: dict[float | None, dict] = {}

    for outcome in outcomes:
        outcome_label = get_outcome_label(outcome)
        side = infer_over_under(outcome_label)

        if side is None:
            side = infer_over_under(label)

        if side is None:
            continue

        line = extract_line(outcome, market)

        # Do not merge different lines into one prop.
        key = line
        row = grouped.setdefault(key, {
            "stat": stat,
            "player": player,
            "line": line,
            "market_id": first_value(market, "id", "marketId"),
        })

        price = get_outcome_price(outcome)

        for key_name, value in price.items():
            row[f"{key_name}_{side}"] = value

    return list(grouped.values())


_OUTCOME_SIDE = {
    "A": "away",
    "H": "home",
    "O": "over",
    "U": "under",
}


def parse_team_market(
    market: dict,
    market_type: str,
    outcomes: list[dict],
) -> dict | None:
    lines = []

    for outcome in outcomes:
        label = get_outcome_label(outcome)
        price = get_outcome_price(outcome)

        entry = {}

        if label:
            entry["label"] = label

        side = _OUTCOME_SIDE.get(str(outcome.get("type") or "").strip().upper())
        if side is None:
            side = infer_over_under(label)

        team = first_value(
            outcome,
            "competitor",
            "team",
            "participant",
            "competitorName",
        )

        if isinstance(team, dict):
            team = first_value(team, "name", "description")

        if not team and label and side not in {"over", "under"}:
            team = label

        if team:
            entry["team"] = str(team)

        if side:
            entry["side"] = side

        points = extract_line(outcome, market)

        if points is not None:
            entry["points"] = points

        entry.update(price)

        if entry:
            lines.append(entry)

    if not lines:
        return None

    return {
        "period": first_value(
            market,
            "period",
            "periodNumber",
            default=0,
        ),
        "market_id": first_value(market, "id", "marketId"),
        "lines": lines,
    }


# ---------------------------------------------------------------------------
# Per-game normalization
# ---------------------------------------------------------------------------

def parse_game(
    summary_event: dict,
    detail_event: dict | None,
    *,
    domain: str,
    detail_status: str,
) -> dict:
    event = detail_event or summary_event

    participants = (
        event_participants(event)
        or event_participants(summary_event)
    )

    label = event_label(event) or event_label(summary_event)

    eid = event_id(event) or event_id(summary_event)

    link = event_link(event) or event_link(summary_event)

    game = {
        "event_id": eid,
        "source_url": (
            absolute_event_url(link, domain)
            if link else None
        ),
        "league": "NBA",
        "start_time": (
            event_start_time(event)
            or event_start_time(summary_event)
        ),
        "label": label,
        "participants": participants,
        "props": [],
        "team_markets": {
            market_type: []
            for market_type in TEAM_MARKET_TYPES
        },
        "other_markets": [],
        "detail_status": detail_status,
    }

    if detail_event is None:
        game["detail_error"] = detail_status
        return game

    seen_props = set()

    for group in extract_groups(event):
        group_label = get_group_label(group)

        for market in extract_markets(group):
            market_label = get_market_label(market, group)
            combined_label = f"{group_label} {market_label}".strip()

            outcomes = extract_market_outcomes(market)

            if not outcomes:
                continue

            team_group = group_label.lower() in {"game lines", "alternate lines"}
            team_type = (
                classify_team_market(combined_label)
                if team_group
                else None
            )

            if team_type:
                block = parse_team_market(
                    market,
                    team_type,
                    outcomes,
                )

                if block:
                    game["team_markets"][team_type].append(block)

                continue

            props = parse_player_prop(
                market,
                combined_label,
                outcomes,
            )

            if props:
                for prop in props:
                    identity = (
                        prop.get("market_id"),
                        prop.get("player"),
                        prop.get("stat"),
                        prop.get("line"),
                    )

                    if identity not in seen_props:
                        seen_props.add(identity)
                        game["props"].append(prop)

                continue

            # Preserve unknown markets for future parser improvements.
            game["other_markets"].append({
                "group": group_label,
                "description": market_label,
                "market_id": first_value(market, "id", "marketId"),
                "outcomes": outcomes,
            })

    return game


# ---------------------------------------------------------------------------
# Snapshot payloads
# ---------------------------------------------------------------------------

def props_payload(base: dict, games: list[dict]) -> dict:
    return {
        **base,
        "snapshot_kind": "props",
        "games": [
            {k: v for k, v in game.items() if k != "team_markets"}
            for game in games
        ],
    }


def team_payload(base: dict, games: list[dict]) -> dict:
    return {
        **base,
        "snapshot_kind": "team",
        "games": [
            {k: v for k, v in game.items() if k != "props"}
            for game in games
        ],
    }


def output_filename(kind: str, now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now(OUTPUT_TZ)

    if now.tzinfo is None:
        now = now.replace(tzinfo=dt.timezone.utc).astimezone(OUTPUT_TZ)
    else:
        now = now.astimezone(OUTPUT_TZ)

    return now.strftime(
        f"bovada_nba_%Y-%m-%d_%H%M%S_{kind}.parquet"
    )


def team_output_path(props_path: str) -> str:
    from src.scrapers.snapshot_io import team_snapshot_path

    return str(team_snapshot_path(props_path))


# ---------------------------------------------------------------------------
# Scraper
# ---------------------------------------------------------------------------

class BovadaScraper:
    def __init__(
        self,
        *,
        domain: str = DEFAULT_DOMAIN,
        workers: int = DEFAULT_WORKERS,
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = DEFAULT_RETRIES,
        output_dir: str = DEFAULT_OUTPUT_DIR,
        live: bool = False,
        save_raw: bool = False,
    ):
        self.domain = domain
        self.workers = max(1, workers)
        self.timeout = timeout
        self.retries = retries
        self.output_dir = Path(output_dir)
        self.live = live
        self.save_raw = save_raw

    def discover_events(self) -> list[dict]:
        session = make_session()

        try:
            payload = request_json(
                session,
                coupon_url(self.domain, self.live),
                timeout=self.timeout,
                retries=self.retries,
            )

        finally:
            session.close()

        events = extract_events(payload)

        # Keep NBA events with usable identifiers.
        events = [
            event for event in events
            if event_id(event) is not None
        ]

        # Deduplicate by event ID.
        deduped = {}

        for event in events:
            deduped[str(event_id(event))] = event

        return list(deduped.values())

    def download_details(
        self,
        events: list[dict],
    ) -> list[tuple[dict, dict | None, str]]:
        results = [None] * len(events)

        with concurrent.futures.ThreadPoolExecutor(
            max_workers=self.workers
        ) as pool:
            futures = {
                pool.submit(
                    fetch_event_detail,
                    event,
                    domain=self.domain,
                    timeout=self.timeout,
                    retries=self.retries,
                ): index
                for index, event in enumerate(events)
            }

            for future in concurrent.futures.as_completed(futures):
                index = futures[future]

                try:
                    results[index] = future.result()

                except Exception as exc:
                    event = events[index]
                    results[index] = (
                        event,
                        None,
                        f"worker_error: {exc}",
                    )

        return results

    def save_raw_payload(
        self,
        fetched_at: dt.datetime,
        events: list[dict],
        detail_results: list[tuple[dict, dict | None, str]],
    ):
        if not self.save_raw:
            return None

        raw_dir = self.output_dir / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)

        stamp = fetched_at.strftime("%Y-%m-%d_%H%M%S")
        path = raw_dir / f"bovada_nba_{stamp}_raw.json"

        payload = {
            "fetched_at": fetched_at.isoformat(),
            "events": events,
            "details": [
                {
                    "event": summary,
                    "detail": detail,
                    "status": status,
                }
                for summary, detail, status in detail_results
            ],
        }

        path.write_text(
            json.dumps(payload, indent=2, default=str),
            encoding="utf-8",
        )

        return str(path)

    def write_snapshots(self, games: list[dict], base: dict):
        from src.scrapers.snapshot_io import write_snapshot

        self.output_dir.mkdir(parents=True, exist_ok=True)

        props_path = self.output_dir / output_filename("props")
        team_path = team_output_path(str(props_path))

        p_payload = props_payload(base, games)
        t_payload = team_payload(base, games)

        props_path = write_snapshot(str(props_path), p_payload)
        team_path = write_snapshot(str(team_path), t_payload)

        return p_payload, str(props_path), str(team_path)

    def load_database(self, games: list[dict], scraped_at: dt.datetime):
        """
        Optional Bovada DB loaders.

        These imports are intentionally isolated: if you have not added the
        Bovada-specific loader functions yet, snapshots are still written.
        """
        try:
            from src.odds.load_snapshots import (
                load_bovada_props_snapshot,
                load_bovada_team_snapshot,
            )

            n_props = load_bovada_props_snapshot(
                games,
                league=LEAGUE,
                scraped_at=scraped_at,
            )

            n_team = load_bovada_team_snapshot(
                games,
                league=LEAGUE,
                scraped_at=scraped_at,
            )

            return True, n_props, n_team

        except ImportError:
            logger.warning(
                "Bovada DB loaders are not installed; snapshots were saved "
                "but no DB upsert was performed."
            )
            return False, 0, 0

        except Exception:
            logger.exception("Bovada database upsert failed")
            return False, 0, 0

    def run_once(self):
        started = time.perf_counter()
        fetched_at = dt.datetime.now(OUTPUT_TZ)

        print(
            f"[BOVADA] Discovering NBA events from {self.domain}",
            flush=True,
        )

        discover_started = time.perf_counter()
        events = self.discover_events()
        discover_s = time.perf_counter() - discover_started

        print(f"[BOVADA] Discovered {len(events)} events", flush=True)

        download_started = time.perf_counter()
        detail_results = self.download_details(events)
        download_s = time.perf_counter() - download_started

        games = []

        for summary, detail, status in detail_results:
            games.append(
                parse_game(
                    summary,
                    detail,
                    domain=self.domain,
                    detail_status=status,
                )
            )

        # Retain all events, including detail failures. This makes incomplete
        # snapshots visible rather than silently dropping games.
        raw_path = self.save_raw_payload(
            fetched_at,
            events,
            detail_results,
        )

        base = {
            "fetched_at": fetched_at.isoformat(timespec="seconds"),
            "source": "bovada",
            "sport": SPORT,
            "league": LEAGUE,
            "list_page": coupon_url(self.domain, self.live),
            "parallel_workers_configured": self.workers,
            "fetch_mode": "http_concurrent",
            "live": self.live,
        }

        write_started = time.perf_counter()
        p_payload, props_path, team_path = self.write_snapshots(
            games,
            base,
        )
        write_s = time.perf_counter() - write_started

        upsert_started = time.perf_counter()
        db_ok, n_props_db, n_team_db = self.load_database(
            games,
            dt.datetime.now(dt.timezone.utc),
        )
        upsert_s = time.perf_counter() - upsert_started

        n_props = sum(len(g.get("props") or []) for g in games)
        n_team = sum(
            len(blocks)
            for game in games
            for blocks in (game.get("team_markets") or {}).values()
        )

        failed_details = sum(
            1 for game in games
            if game.get("detail_status") != "success"
        )

        total_s = time.perf_counter() - started

        perf = {
            "discover_s": round(discover_s, 3),
            "download_s": round(download_s, 3),
            "write_s": round(write_s, 3),
            "upsert_s": round(upsert_s, 3),
            "total_s": round(total_s, 3),
            "games": len(games),
            "detail_failures": failed_details,
            "props": n_props,
            "team_market_blocks": n_team,
            "db_ok": db_ok,
        }

        print(
            "BOVADA_PERF " + json.dumps(perf, sort_keys=True),
            flush=True,
        )

        print(f"[BOVADA] Props snapshot: {props_path}")
        print(f"[BOVADA] Team snapshot:  {team_path}")

        if raw_path:
            print(f"[BOVADA] Raw snapshot:   {raw_path}")

        return p_payload, db_ok


# ---------------------------------------------------------------------------
# CLI / scheduler
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--once",
        action="store_true",
        help="Run once and exit.",
    )

    parser.add_argument(
        "--interval",
        type=float,
        default=300,
        help="Start-to-start interval in seconds. Default: 300.",
    )

    parser.add_argument(
        "--workers",
        type=int,
        default=DEFAULT_WORKERS,
    )

    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
    )

    parser.add_argument(
        "--retries",
        type=int,
        default=DEFAULT_RETRIES,
    )

    parser.add_argument(
        "--domain",
        default=DEFAULT_DOMAIN,
    )

    parser.add_argument(
        "--output-dir",
        default=DEFAULT_OUTPUT_DIR,
    )

    parser.add_argument(
        "--live",
        action="store_true",
    )

    parser.add_argument(
        "--raw",
        action="store_true",
        help="Save raw coupon and event-detail JSON.",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    scraper = BovadaScraper(
        domain=args.domain,
        workers=args.workers,
        timeout=args.timeout,
        retries=args.retries,
        output_dir=args.output_dir,
        live=args.live,
        save_raw=args.raw,
    )

    if args.once:
        _, db_ok = scraper.run_once()
        return 0 if db_ok else 0

    interval = max(30.0, args.interval)

    print(
        f"[BOVADA] Starting scheduler: every {interval:.0f}s "
        f"with {args.workers} workers",
        flush=True,
    )

    next_run = time.monotonic()

    while True:
        try:
            scraper.run_once()

        except KeyboardInterrupt:
            print("\n[BOVADA] Stopped.")
            return 0

        except Exception:
            logger.exception("Bovada scrape cycle failed")

        # Fixed start-to-start schedule. If a cycle runs longer than the
        # interval, start the next cycle immediately instead of overlapping.
        next_run += interval
        delay = next_run - time.monotonic()

        if delay <= 0:
            next_run = time.monotonic()
            continue

        time.sleep(delay)


if __name__ == "__main__":
    sys.exit(main())
