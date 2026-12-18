"""Pinnacle tennis scraper — match lines and player props.

Matchups come from the guest Arcadia tennis board (sport 33). Each match is the
parent row. The games handicap and total are the child row, and set spreads and
total sets stay on the parent. First-set markets are left out. Player props are
full-match specials.

Snapshots land in ``data/props/pinnacle/tennis``. The odds database does not
accept a tennis league yet, so the files are the deliverable.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import time
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import requests

try:
    from selenium.webdriver.common.by import By  # type: ignore[import-untyped]
    from selenium.webdriver.support import expected_conditions as EC  # type: ignore[import-untyped]
    from selenium.webdriver.support.wait import WebDriverWait  # type: ignore[import-untyped]
except ImportError:
    By = EC = WebDriverWait = None  # type: ignore[assignment,misc]

try:
    from .paths import ensure_repo_on_path
except ImportError:  # python tennis_pinnacle.py from this directory
    from paths import ensure_repo_on_path

_ROOT = str(ensure_repo_on_path(__file__))

from src.scrapers.game_clock import game_has_started  # noqa: E402
from src.scrapers.nba.nba_pinnacle import (  # noqa: E402
    _american_display,
    _clean_player_name,
    _slug_from_matchup_participants,
    _slugify_team_name,
    convert_american_odds,
    get_pinnacle_odds_from_market_id,
)
from src.scrapers.pinnacle_arcadia import (  # noqa: E402
    MatchupCapture,
    absorb_matchup_bodies,
    build_game_record,
    collect_games,
    remember_guest_headers,
)

logger = logging.getLogger(__name__)

SPORT_ID = 33
PINNACLE_ORIGIN = "https://www.pinnacle.com"
LIST_PAGE = f"{PINNACLE_ORIGIN}/en/tennis/matchups/"
MATCHUPS_URL = (
    f"https://guest.api.arcadia.pinnacle.com/0.1/sports/{SPORT_ID}/matchups?brandId=0"
)
_DEFAULT_OUTPUT_DIR = os.path.join(_ROOT, "data", "props", "pinnacle", "tennis", "props")
_OUTPUT_TZ = ZoneInfo("America/Los_Angeles")
_GAME_LINE_KEYS = ("moneyline", "spread", "total", "set_spread", "total_sets")
_PERIOD_PROP = re.compile(
    r"(^period_\d+_)|(\b[1-5](?:st|nd|rd|th)\s+set\b)|(\bset\s+[1-5]\b)",
    re.IGNORECASE,
)
_SKIP_LEAGUE = re.compile(r"\b(futures|outright|winner)\b", re.IGNORECASE)
_UNIT_SUFFIX = re.compile(r"\s*\((?:games|sets)\)\s*$", re.IGNORECASE)
_GAME_PATH_RE = re.compile(
    r"/en/tennis/(?P<league>[\w.-]+)/(?P<slug>[\w.-]+)/(?P<mid>\d+)/?",
    re.IGNORECASE,
)
_PROP_UNITS = {
    "aces": "aces",
    "double faults": "double_faults",
    "double fault": "double_faults",
    "games won": "games_won",
    "break points": "break_points",
    "breakpoints": "break_points",
    "tie breaks": "tie_breaks",
    "tiebreaks": "tie_breaks",
}
_GUEST_HEADERS = {
    "Accept": "application/json",
    "Referer": LIST_PAGE,
    "Origin": PINNACLE_ORIGIN,
}


def max_games() -> int:
    raw = os.environ.get("PINNACLE_MAX_GAMES", "50").strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"PINNACLE_MAX_GAMES must be an integer, got {raw!r}") from exc
    if value < 1:
        raise ValueError(f"PINNACLE_MAX_GAMES must be at least 1, got {value}")
    return value


def _strip_unit_suffix(name: str) -> str:
    return _UNIT_SUFFIX.sub("", name).strip()


def _league_name(row: dict[str, Any]) -> str:
    league = row.get("league")
    if not isinstance(league, dict):
        return ""
    return str(league.get("name") or "").strip()


def upcoming_matches(rows: list[Any]) -> list[dict[str, Any]]:
    """Parent pregame matches. Games-child rows and futures boards are dropped."""
    kept: list[dict[str, Any]] = []
    for row in rows or []:
        if not isinstance(row, dict) or row.get("type") != "matchup":
            continue
        if row.get("parentId") is not None:
            continue
        if row.get("isLive"):
            continue
        name = _league_name(row)
        if not name or _SKIP_LEAGUE.search(name):
            continue
        if game_has_started(row.get("startTime") or row.get("start_time"), status=row.get("status")):
            continue
        if _slug_from_matchup_participants(row.get("participants") or []) is None:
            continue
        kept.append(row)
    kept.sort(key=lambda row: (str(row.get("startTime") or ""), int(row.get("id") or 0)))
    return kept


def game_url(row: dict[str, Any]) -> str:
    slug = _slug_from_matchup_participants(row.get("participants") or [])
    league = _slugify_team_name(_league_name(row))
    matchup_id = row.get("id")
    if not slug or not league or matchup_id is None:
        raise ValueError(f"Pinnacle tennis match {matchup_id} has no canonical URL")
    return f"{PINNACLE_ORIGIN}/en/tennis/{league}/{slug}/{matchup_id}/"


def matchup_id_from_url(raw: str) -> str:
    match = _GAME_PATH_RE.search(raw or "")
    if not match:
        return ""
    return match.group("mid")


def parse_game_url(raw: str) -> tuple[str | None, str | None]:
    match = _GAME_PATH_RE.search(raw or "")
    if not match:
        return None, None
    return match.group("mid"), match.group("slug")


def _prop_stat(market: dict[str, Any]) -> str | None:
    if market.get("type") != "special":
        return None
    special = market.get("special") if isinstance(market.get("special"), dict) else {}
    category = str(special.get("category") or "")
    description = str(special.get("description") or "")
    units = str(market.get("units") or "").strip()
    if "future" in category.lower() or "outright" in category.lower():
        return None
    if any(_PERIOD_PROP.search(text) for text in (units, description, category)):
        return None
    periods = [
        period.get("period")
        for period in (market.get("periods") or [])
        if isinstance(period, dict) and period.get("period") is not None
    ]
    if periods and 0 not in periods:
        return None
    mapped = _PROP_UNITS.get(units.lower())
    if mapped:
        return mapped
    if category.lower() != "player props" or not units:
        return None
    slug = re.sub(r"[^a-z0-9]+", "_", units.lower()).strip("_")
    return slug or None


def props_from_arrays(
    straight: list[dict[str, Any]],
    related: list[dict[str, Any]],
    *,
    odds_format: str = "both",
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for market in related:
        if not isinstance(market, dict):
            continue
        stat = _prop_stat(market)
        market_id = market.get("id")
        if not stat or market_id is None:
            continue
        special = market.get("special") if isinstance(market.get("special"), dict) else {}
        decimals, line, american = get_pinnacle_odds_from_market_id(market_id, straight)
        if not decimals or line == 0:
            continue
        row: dict[str, Any] = {
            "stat": stat,
            "player": _clean_player_name(str(special.get("description") or "")),
            "line": line,
            "market_id": market_id,
        }
        if odds_format in ("both", "decimal"):
            row["decimal_over"] = decimals[0]
            row["decimal_under"] = decimals[1] if len(decimals) > 1 else None
        if odds_format in ("both", "american") and american:
            row["american_over"] = _american_display(american[0])
            row["american_under"] = _american_display(american[1]) if len(american) > 1 else None
        rows.append(row)
    return rows


def _units_by_id(related: list[dict[str, Any]]) -> dict[int, str]:
    units: dict[int, str] = {}
    for row in related:
        if not isinstance(row, dict) or row.get("type") != "matchup" or row.get("id") is None:
            continue
        try:
            units[int(row["id"])] = str(row.get("units") or "")
        except (TypeError, ValueError):
            continue
    return units


def _names_by_alignment(related: list[dict[str, Any]], matchup_id: int) -> dict[str, str]:
    for row in related:
        if not isinstance(row, dict) or row.get("type") != "matchup":
            continue
        try:
            if int(row.get("id")) != matchup_id:
                continue
        except (TypeError, ValueError):
            continue
        names: dict[str, str] = {}
        for part in row.get("participants") or []:
            if not isinstance(part, dict):
                continue
            align = part.get("alignment")
            name = part.get("name")
            if align and name:
                names[str(align)] = _strip_unit_suffix(str(name))
        return names
    return {}


def _line_key(units: str, market_type: str, *, is_parent: bool) -> str | None:
    if is_parent or units.strip().lower() == "sets":
        return {"moneyline": "moneyline", "spread": "set_spread", "total": "total_sets"}.get(market_type)
    if units.strip().lower() == "games":
        return {"spread": "spread", "total": "total"}.get(market_type)
    return None


def _price_lines(prices: list[Any], names: dict[str, str]) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    for price in prices:
        if not isinstance(price, dict):
            continue
        entry: dict[str, Any] = {}
        designation = price.get("designation")
        if designation:
            entry["side"] = designation
            team = names.get(str(designation))
            if team:
                entry["team"] = team
        if price.get("points") is not None:
            entry["points"] = price["points"]
        raw_price = price.get("price")
        if raw_price is not None:
            entry["american"] = _american_display(raw_price)
            entry["decimal"] = convert_american_odds([float(raw_price)])[0]
        if entry:
            lines.append(entry)
    return lines


def team_markets_from_arrays(
    straight: list[dict[str, Any]],
    related: list[dict[str, Any]],
    matchup_id: str,
    participants: list[str] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Full-match moneyline, game spread/total, set spread, and total sets."""
    del participants
    out: dict[str, list[dict[str, Any]]] = {key: [] for key in _GAME_LINE_KEYS}
    try:
        parent_id = int(matchup_id)
    except (TypeError, ValueError):
        return out
    units = _units_by_id(related)
    for row in straight:
        if not isinstance(row, dict):
            continue
        market_type = row.get("type")
        if market_type not in {"moneyline", "spread", "total"}:
            continue
        if row.get("period", 0) != 0:
            continue
        try:
            row_id = int(row.get("matchupId"))
        except (TypeError, ValueError):
            continue
        if row_id == parent_id:
            key = _line_key(units.get(row_id, "Sets"), str(market_type), is_parent=True)
        else:
            child_units = units.get(row_id)
            if not child_units:
                continue
            key = _line_key(child_units, str(market_type), is_parent=False)
        if not key:
            continue
        prices = row.get("prices") or []
        lines = _price_lines(prices, _names_by_alignment(related, row_id))
        if not lines:
            continue
        block: dict[str, Any] = {"period": 0, "lines": lines}
        if row.get("isAlternate"):
            block["is_alternate"] = True
        out[key].append(block)
    return out


def output_filename(now: datetime | None = None) -> str:
    when = now or datetime.now(_OUTPUT_TZ)
    if when.tzinfo is None:
        when = when.replace(tzinfo=_OUTPUT_TZ)
    else:
        when = when.astimezone(_OUTPUT_TZ)
    return when.strftime("pinnacle_tennis_%Y-%m-%d_%H%M%S_props.parquet")


def resolve_props_output_path(*, now: datetime | None = None) -> str:
    filename = output_filename(now)
    env_file = (
        os.environ.get("PINNACLE_TENNIS_OUTPUT", "").strip()
        or os.environ.get("PINNACLE_OUTPUT", "").strip()
    )
    if env_file:
        expanded = os.path.expanduser(env_file)
        if expanded.lower().endswith((".json", ".parquet")) and not os.path.isdir(expanded):
            from src.scrapers.snapshot_io import parquet_path

            return str(parquet_path(expanded))
        os.makedirs(expanded, exist_ok=True)
        return os.path.join(expanded, filename)
    env_dir = (
        os.environ.get("PINNACLE_TENNIS_OUTPUT_DIR", "").strip()
        or os.environ.get("PINNACLE_OUTPUT_DIR", "").strip()
    )
    directory = os.path.expanduser(env_dir) if env_dir else _DEFAULT_OUTPUT_DIR
    os.makedirs(directory, exist_ok=True)
    return os.path.join(directory, filename)


def save_snapshots(
    games: list[dict[str, Any]],
    path: str,
    *,
    list_page: str = LIST_PAGE,
) -> tuple[str, str]:
    from src.scrapers.snapshot_io import team_snapshot_path, write_snapshot

    base = {
        "fetched_at": datetime.now(_OUTPUT_TZ).isoformat(timespec="seconds"),
        "source": "pinnacle",
        "sport": "tennis",
        "league": "tennis",
        "list_page": list_page,
    }
    props_payload = {
        **base,
        "snapshot_kind": "props",
        "games": [{key: value for key, value in game.items() if key != "team_markets"} for game in games],
    }
    team_payload = {
        **base,
        "snapshot_kind": "team",
        "games": [{key: value for key, value in game.items() if key != "props"} for game in games],
    }
    props_path = str(write_snapshot(path, props_payload))
    team_path = str(write_snapshot(team_snapshot_path(props_path), team_payload))
    return props_path, team_path


def fetch_matchups() -> list[dict[str, Any]]:
    response = requests.get(MATCHUPS_URL, headers=_GUEST_HEADERS, timeout=30)
    if response.status_code != 200:
        raise RuntimeError(f"Pinnacle tennis matchups HTTP {response.status_code}")
    payload = response.json()
    if not isinstance(payload, list):
        raise RuntimeError("Pinnacle tennis matchups response was not a list")
    return [row for row in payload if isinstance(row, dict)]


class TennisPinnacle:
    """Guest-API tennis board. Chrome is only the fallback when a market fetch misses."""

    league = "tennis"

    def __init__(self) -> None:
        self.matchups_url = LIST_PAGE
        self.odds_format = os.environ.get("PINNACLE_ODDS_FORMAT", "both").strip().lower()
        if self.odds_format not in {"both", "decimal", "american"}:
            self.odds_format = "both"
        self.arcadia_timeout = float(os.environ.get("PINNACLE_ARCADIA_TIMEOUT", "90"))
        self.arcadia_poll = float(os.environ.get("PINNACLE_ARCADIA_POLL", "0.22"))
        self.post_arcadia_buffer = float(os.environ.get("PINNACLE_POST_ARCADIA_BUFFER", "0.08"))
        self.discover_wait = float(os.environ.get("PINNACLE_DISCOVER_WAIT", "20"))
        self.parallel_workers = 1
        self._guest_headers: dict[str, str] = {}

    def props_from_arcadia_arrays(
        self,
        straight: list[dict[str, Any]],
        related: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        return props_from_arrays(straight, related, odds_format=self.odds_format)

    def team_markets_from_arcadia_arrays(
        self,
        straight: list[dict[str, Any]],
        related: list[dict[str, Any]],
        matchup_id: str,
        participants: list[str],
    ) -> dict[str, list[dict[str, Any]]]:
        return team_markets_from_arrays(straight, related, matchup_id, participants)

    def _chrome_visible(self) -> bool:
        return os.environ.get("PINNACLE_CHROME_VISIBLE", "").lower() in {"1", "true", "yes"}

    def _build_driver(self, worker_id: int | None = None, *, discovery: bool = False):
        del worker_id
        if WebDriverWait is None:
            raise RuntimeError("Install selenium (pip install selenium) to run the Pinnacle browser fallback.")
        from selenium import webdriver  # type: ignore[import-untyped]
        from selenium.webdriver.chrome.options import Options  # type: ignore[import-untyped]

        options = Options()
        if not discovery and os.environ.get("PINNACLE_MATCHUP_NORMAL_LOAD", "").lower() not in {
            "1",
            "true",
            "yes",
        }:
            options.page_load_strategy = "eager"
        options.add_argument("--window-size=1400,1000")
        options.add_argument("--disable-extensions")
        options.add_argument("--disable-blink-features=AutomationControlled")
        if not self._chrome_visible():
            options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--lang=en-US")
        options.set_capability("goog:loggingPrefs", {"performance": "ALL"})
        driver = webdriver.Chrome(options=options)
        driver.implicitly_wait(0)
        driver.execute_cdp_cmd("Network.enable", {})
        driver.set_page_load_timeout(120)
        return driver

    def _drain_guest_headers(self, driver) -> None:
        try:
            entries = driver.get_log("performance")
        except Exception:
            logger.warning("Pinnacle performance log read failed", exc_info=True)
            return
        for entry in entries:
            try:
                message = json.loads(entry["message"]).get("message") or {}
            except (json.JSONDecodeError, TypeError, KeyError):
                continue
            if message.get("method") != "Network.requestWillBeSent":
                continue
            request = (message.get("params") or {}).get("request") or {}
            url = request.get("url") or ""
            if "guest.api.arcadia.pinnacle.com" not in url:
                continue
            remember_guest_headers(self._guest_headers, request.get("headers") or {})

    def _response_body_json(self, driver, request_id: str) -> Any | None:
        try:
            body = driver.execute_cdp_cmd("Network.getResponseBody", {"requestId": request_id})
        except Exception:
            logger.debug("Pinnacle response body unavailable for %s", request_id, exc_info=True)
            return None
        blob = body.get("body") or ""
        if not blob:
            return None
        if body.get("base64Encoded"):
            try:
                blob = base64.b64decode(blob).decode("utf-8", errors="replace")
            except (ValueError, UnicodeError):
                return None
        try:
            return json.loads(blob)
        except json.JSONDecodeError:
            return None

    def _finished_arcadia_requests(self, driver) -> dict[str, str]:
        urls_by_rid: dict[str, str] = {}
        finished: dict[str, str] = {}
        try:
            entries = driver.get_log("performance")
        except Exception:
            logger.warning("Pinnacle performance log read failed", exc_info=True)
            return finished
        for entry in entries:
            try:
                message = json.loads(entry["message"]).get("message") or {}
            except (json.JSONDecodeError, TypeError, KeyError):
                continue
            method = message.get("method")
            params = message.get("params") or {}
            request_id = params.get("requestId")
            if method == "Network.requestWillBeSent":
                request = params.get("request") or {}
                url = request.get("url") or ""
                if request_id and "guest.api.arcadia.pinnacle.com" in url:
                    urls_by_rid[request_id] = url
                    remember_guest_headers(self._guest_headers, request.get("headers") or {})
            elif method == "Network.responseReceived":
                url = (params.get("response") or {}).get("url") or ""
                if request_id and "guest.api.arcadia.pinnacle.com" in url:
                    urls_by_rid[request_id] = url
            elif method == "Network.loadingFinished" and request_id:
                url = urls_by_rid.get(request_id)
                if url and "/matchups/" in url and "guest.api.arcadia.pinnacle.com" in url:
                    finished[request_id] = url
        return finished

    def _poll_matchup_arcadia_ready(
        self,
        driver,
        matchup_id: str,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        state = MatchupCapture()
        deadline = time.time() + max(5.0, self.arcadia_timeout)
        while time.time() < deadline:
            absorb_matchup_bodies(
                state,
                self._finished_arcadia_requests(driver),
                matchup_id,
                lambda request_id: self._response_body_json(driver, request_id),
            )
            if state.ready:
                if self.post_arcadia_buffer > 0:
                    time.sleep(self.post_arcadia_buffer)
                return state.straight, state.related
            time.sleep(max(0.1, self.arcadia_poll))
        return state.straight, state.related

    def scrape_matchup_via_browser(self, driver, game_url_value: str) -> dict[str, Any]:
        if WebDriverWait is None or By is None or EC is None:
            raise RuntimeError("Install selenium (pip install selenium) to run the Pinnacle browser fallback.")
        matchup_id, slug = parse_game_url(game_url_value)
        if not matchup_id:
            return {
                "matchup_id": None,
                "source_url": game_url_value,
                "league": "TENNIS",
                "props": [],
                "team_markets": {},
            }
        driver.get(game_url_value)
        WebDriverWait(driver, 90).until(EC.presence_of_element_located((By.CSS_SELECTOR, "#root")))
        straight, related = self._poll_matchup_arcadia_ready(driver, matchup_id)
        return build_game_record(
            self,
            game_url=game_url_value,
            current_url=driver.current_url,
            matchup_id=matchup_id,
            slug=slug,
            straight=straight,
            raw_markets=related,
        )

    def capture_guest_headers(self) -> dict[str, str]:
        """Open the tennis board once and keep the guest headers that page used."""
        driver = self._build_driver(discovery=True)
        try:
            driver.get(self.matchups_url)
            deadline = time.time() + max(1.0, self.discover_wait)
            while time.time() < deadline and not self._guest_headers:
                self._drain_guest_headers(driver)
                if self._guest_headers:
                    break
                time.sleep(0.3)
            self._drain_guest_headers(driver)
            return dict(self._guest_headers)
        finally:
            driver.quit()


def run() -> int:
    from src.scrapers.stage_report import StageReport

    report = StageReport(book="pinnacle", league="tennis")
    started = time.perf_counter()
    try:
        rows = fetch_matchups()
        matches = upcoming_matches(rows)[: max_games()]
        urls = [game_url(row) for row in matches]
        scraper = TennisPinnacle()
        discover_s = time.perf_counter() - started
        headers: dict[str, str] = {}
        if urls and os.environ.get("PINNACLE_HTTP", "1").strip().lower() not in {"0", "false", "no"}:
            headers = scraper.capture_guest_headers()
        download_started = time.perf_counter()
        games, stats = collect_games(
            scraper,
            urls,
            guest_headers=headers,
            parse_url=parse_game_url,
        )
        download_s = time.perf_counter() - download_started
        before = len(games)
        games = [game for game in games if not game_has_started(game.get("start_time"))]
        if len(games) != before:
            logger.info("Skipping %s Pinnacle tennis game(s) that already started", before - len(games))
        props_path, team_path = save_snapshots(games, resolve_props_output_path())
        n_props = sum(len(game.get("props") or []) for game in games)
        n_lines = sum(
            len(block)
            for game in games
            for block in (game.get("team_markets") or {}).values()
            if isinstance(block, list)
        )
        report.set_stage("discover", discover_s)
        report.set_stage("download", download_s)
        report.set_stage("total", time.perf_counter() - started)
        report.mark_json(ok=True, rows=n_props)
        try:
            from datetime import datetime, timezone

            from src.odds.load_snapshots import (
                load_pinnacle_props_snapshot,
                load_pinnacle_team_snapshot,
            )

            when = datetime.now(timezone.utc)
            n = load_pinnacle_props_snapshot(games, league="tennis", scraped_at=when)
            load_pinnacle_team_snapshot(games, league="tennis", scraped_at=when)
            report.mark_db(ok=True, rows=n)
        except Exception as exc:
            report.mark_db(ok=False, rows=0)
            logger.error("Pinnacle tennis ingest failed (snapshot kept): %s", exc)
        report.rate_limits = stats.rate_limits
        logger.info(
            "Wrote Pinnacle tennis snapshots: games=%s props=%s team_lines=%s props_path=%s team_path=%s",
            len(games),
            n_props,
            n_lines,
            props_path,
            team_path,
        )
        return report.log_and_exit_code()
    except Exception as exc:
        logger.exception("Pinnacle tennis scrape failed")
        report.mark_json(ok=False, rows=0)
        report.error = str(exc)
        report.set_stage("total", time.perf_counter() - started)
        return report.log_and_exit_code()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)-8s] %(name)s: %(message)s")
    raise SystemExit(run())


if __name__ == "__main__":
    main()
