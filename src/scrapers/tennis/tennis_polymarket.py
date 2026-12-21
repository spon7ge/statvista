#!/usr/bin/env python3
"""
tennis_polymarket.py
Scrape tennis match lines (moneyline, game/set spreads, game/set totals) and player props
from Polymarket.

Writes player props and match lines into sibling folders:
  data/props/polymarket/tennis/props
  data/props/polymarket/tennis/team     (match lines; same folder name as the NBA/NFL scrapers)

Data sources:
  - Gamma API  (events/markets metadata):  https://gamma-api.polymarket.com
  - CLOB API   (live order books):         https://clob.polymarket.com

Reads POLYMARKET_API_KEY from the repo-root .env and sends it as POLY_API_KEY.

Usage:
  pip install requests python-dotenv
  python tennis_polymarket.py                    # all open tennis matches
  python tennis_polymarket.py --date 2026-12-21  # only matches on that date (US/Eastern)
  python tennis_polymarket.py --days 2           # only matches in the next 2 days
  python tennis_polymarket.py --tour atp         # atp | wta | challenger | itf
  python tennis_polymarket.py --no-clob          # skip live order books, use Gamma prices
  python tennis_polymarket.py --only props       # game_lines | props | all
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv

try:
    from .paths import ensure_repo_on_path
except ImportError:  # python tennis_polymarket.py from this directory
    from paths import ensure_repo_on_path

_ROOT = str(ensure_repo_on_path(__file__))
LEAGUE = "tennis"
_DEFAULT_OUTPUT_DIR = os.path.join(_ROOT, "data", "props", "polymarket", LEAGUE)
TEAM_MARKET_TYPES = ("moneyline", "spread", "total")
TEAM_DIRNAME = "team"  # match lines folder; kept as "team" to match the other league scrapers
_STALE_AFTER = timedelta(hours=12)


def repo_dotenv_path() -> str:
    """Repo-root ``.env``, where ``POLYMARKET_API_KEY`` lives."""
    return os.path.join(_ROOT, ".env")


def load_repo_env() -> None:
    load_dotenv(repo_dotenv_path())


def api_key() -> str:
    """Return ``POLYMARKET_API_KEY`` after loading the repo ``.env``."""
    load_repo_env()
    return os.getenv("POLYMARKET_API_KEY", "").strip().strip("'").strip('"')


def apply_api_key() -> str:
    """Attach ``POLYMARKET_API_KEY`` to outbound requests as ``POLY_API_KEY``."""
    key = api_key()
    if not key:
        raise RuntimeError("POLYMARKET_API_KEY is missing from the repo-root .env")
    session.headers["POLY_API_KEY"] = key
    return key


load_repo_env()

GAMMA = os.getenv("POLYMARKET_GAMMA_URL", "https://gamma-api.polymarket.com").rstrip("/")
CLOB = os.getenv("POLYMARKET_CLOB_URL", "https://clob.polymarket.com").rstrip("/")
# Filter by tag slug by default; set POLYMARKET_TENNIS_TAG_ID to filter by numeric tag id instead.
TENNIS_TAG_SLUG = os.getenv("POLYMARKET_TENNIS_TAG_SLUG", "tennis")
TENNIS_TAG_ID = os.getenv("POLYMARKET_TENNIS_TAG_ID", "").strip()
ET = ZoneInfo("America/New_York")

session = requests.Session()
session.headers.update({"Accept": "application/json", "User-Agent": "tennis-polymarket-scraper/1.0"})


# ----------------------------------------------------------------------------- HTTP
def http_json(method, url, params=None, body=None, retries=5):
    last_err = None
    for attempt in range(retries):
        try:
            r = session.request(method, url, params=params, json=body, timeout=25)
            if r.status_code == 429 or r.status_code >= 500:
                last_err = f"HTTP {r.status_code}"
                time.sleep(1.5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            last_err = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{method} {url} failed after {retries} tries: {last_err}")


# ----------------------------------------------------------------------------- helpers
def as_list(v):
    """Gamma returns outcomes/outcomePrices/clobTokenIds as JSON-encoded strings."""
    if v is None:
        return []
    if isinstance(v, list):
        return v
    try:
        out = json.loads(v)
        return out if isinstance(out, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def parse_dt(s):
    if not s:
        return None
    s = str(s).strip().replace(" ", "T").replace("Z", "+00:00")
    if re.search(r"[+-]\d{2}$", s):  # "+00" -> "+00:00"
        s += ":00"
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def american_odds(p):
    """Probability (0-1 share price) -> American odds."""
    if p is None or p <= 0 or p >= 1:
        return None
    return round(-100 * p / (1 - p)) if p >= 0.5 else round(100 * (1 - p) / p)


def fmt_american(o):
    return "" if o is None else (f"+{o}" if o > 0 else str(o))


# ----------------------------------------------------------------------------- event metadata
GENERIC_TAGS = {"tennis", "sports", "games", "game", "match", "matches", "atp", "wta",
                "challenger", "itf", "men's tennis", "women's tennis", "hide from new", "recurring"}
TOUR_PATTERNS = (("challenger", "challenger"), ("itf", "itf"), ("wta", "wta"), ("atp", "atp"))
MATCH_TITLE_RE = re.compile(r"\s(?:vs\.?|v\.?)\s", re.I)
_TITLE_PREFIX_RE = re.compile(r"^[^:]+:\s+")


def event_meta(ev):
    """Best-effort (tour, tournament) from the event's tags/series/title."""
    labels = []
    for t in ev.get("tags") or []:
        if isinstance(t, dict):
            labels.append((t.get("label") or t.get("slug") or "").strip())
    hay = " ".join(labels + [ev.get("title") or "", ev.get("slug") or ""]).lower()
    tour = next((name for pat, name in TOUR_PATTERNS if re.search(rf"\b{pat}\b", hay)), "")

    tournament = ""
    series = ev.get("series") or []
    if series and isinstance(series[0], dict):
        tournament = series[0].get("title") or ""
    if not tournament:
        tournament = next((l for l in labels if l and l.lower() not in GENERIC_TAGS), "")
    if not tournament:
        title = ev.get("title") or ""
        if ": " in title:
            tournament = title.split(": ", 1)[0]
    return tour.upper(), tournament


def game_title(title: str | None) -> str:
    """Drop a tournament prefix so snapshots store ``Player A vs Player B``."""
    text = (title or "").strip()
    if MATCH_TITLE_RE.search(text) and ": " in text:
        return _TITLE_PREFIX_RE.sub("", text, count=1).strip()
    return text


# ----------------------------------------------------------------------------- classification
# "Jannik Sinner: Aces O/U 8.5"
PROP_OU_RE = re.compile(r"^(?P<player>[^:]+?):\s*(?P<stat>.+?)\s+O/U\s+(?P<line>-?\d+(?:\.\d+)?)", re.I)
# "Will Carlos Alcaraz hit 10+ aces?"
PROP_MILESTONE_RE = re.compile(
    r"^(?:will\s+)?(?P<player>.+?)\s+(?:serve|hit|record|have|get|make|win)\s+"
    r"(?P<line>\d+(?:\.\d+)?)\+\s+(?P<stat>.+?)\??$", re.I)
# "Game Handicap: Sinner (-3.5)" / "Spread: Sinner (-1.5)" -> team is whatever follows the last colon
SPREAD_Q_RE = re.compile(r"(?P<team>[^:(]+?)\s*\((?P<line>[+-]?\d+(?:\.\d+)?)\)", re.I)
TOTAL_Q_RE = re.compile(r"O/U\s+(?P<line>\d+(?:\.\d+)?)", re.I)
# Matched against sportsMarketType
PROP_KEYWORDS = ("ace", "double_fault", "double fault", "break_point", "first_serve", "player")
SKIP_MARKET_TYPES = {
    "tennis_completed_match",
    "tennis_first_set_winner",
    "tennis_set_winner",
}

SET_PERIODS = (
    ("S1", ("first_set", "1st_set", "set_1", "first set", "1st set", "set 1")),
    ("S2", ("second_set", "2nd_set", "set_2", "second set", "2nd set", "set 2")),
    ("S3", ("third_set", "3rd_set", "set_3", "third set", "3rd set", "set 3")),
    ("S4", ("fourth_set", "4th_set", "set_4", "fourth set", "4th set", "set 4")),
    ("S5", ("fifth_set", "5th_set", "set_5", "fifth set", "5th set", "set 5")),
)


def period_of(smt, question):
    s = f"{smt} {question}".lower()
    for code, words in SET_PERIODS:
        if any(w in s for w in words):
            return code
    return "MATCH"


def unit_of(mtype, smt, question):
    """For spreads/totals: are we counting games or sets? Period words are stripped first so
    'first_set_totals' (games in set 1) isn't mistaken for a total-sets market."""
    if mtype not in ("spread", "total"):
        return ""
    s = f"{smt} {question}".lower()
    for _, words in SET_PERIODS:
        for w in words:
            s = s.replace(w, " ")
    return "sets" if re.search(r"(?:\b|_)sets?(?:\b|_)", s) else "games"


def parse_prop(question):
    for rx in (PROP_OU_RE, PROP_MILESTONE_RE):
        m = rx.match(question or "")
        if m and not MATCH_TITLE_RE.search(m.group("player")):
            stat = m.group("stat").strip()
            # "Total Games O/U 22.5" after a match title is a match total, not a prop
            if re.fullmatch(r"(?:total\s+)?(?:games|sets)", stat, re.I):
                return None, None, None
            return m.group("player").strip(), stat, to_float(m.group("line"))
    return None, None, None


def classify(market):
    smt = (market.get("sportsMarketType") or "").lower()
    q = market.get("question") or ""
    outcomes = as_list(market.get("outcomes"))
    lo = [o.lower() for o in outcomes]

    if smt in SKIP_MARKET_TYPES or smt.endswith("_set_winner") or smt.endswith("set_winner"):
        return "other"
    if any(k in smt for k in PROP_KEYWORDS):
        return "player_prop"
    if "spread" in smt or "handicap" in smt:
        return "spread"
    if "total" in smt:
        return "total"
    if smt == "moneyline" or "match_winner" in smt:
        return "moneyline"
    if parse_prop(q)[0]:
        return "player_prop"
    # Fallbacks for markets without sportsMarketType
    ql = q.lower()
    if ql.startswith("spread") or "handicap" in ql:
        return "spread"
    if TOTAL_Q_RE.search(q) and any(o.startswith(("over", "under")) for o in lo):
        return "total"
    if MATCH_TITLE_RE.search(q) and len(outcomes) == 2 and "yes" not in lo:
        return "moneyline"
    return "other"


# ----------------------------------------------------------------------------- fetch
def fetch_tennis_events():
    events, offset, limit = [], 0, 100
    tag_filter = {"tag_id": int(TENNIS_TAG_ID)} if TENNIS_TAG_ID else {"tag_slug": TENNIS_TAG_SLUG}
    while True:
        batch = http_json("GET", f"{GAMMA}/events", params={
            **tag_filter, "closed": "false", "active": "true",
            "limit": limit, "offset": offset,
        })
        if not batch:
            break
        events.extend(batch)
        if len(batch) < limit:
            break
        offset += limit
    return events


def is_game_event(event):
    """True for a scheduled match. Futures can share the tennis tag without a start."""
    title = event.get("title") or ""
    if not MATCH_TITLE_RE.search(title):
        return False
    for m in event.get("markets") or []:
        if m.get("gameStartTime") and (m.get("sportsMarketType") or "").lower() == "moneyline":
            return True
    return False


def fetch_books(token_ids, chunk=50):
    """Batch order books from CLOB -> {token_id: (best_bid, best_ask, bid_size, ask_size)}."""
    out = {}
    ids = [t for t in dict.fromkeys(token_ids) if t]
    for i in range(0, len(ids), chunk):
        body = [{"token_id": t} for t in ids[i:i + chunk]]
        try:
            books = http_json("POST", f"{CLOB}/books", body=body)
        except RuntimeError as e:
            print(f"  ! book batch failed ({e}); continuing", file=sys.stderr)
            continue
        for b in books or []:
            tid = b.get("asset_id")
            bids = [(to_float(x.get("price")), to_float(x.get("size"))) for x in b.get("bids") or []]
            asks = [(to_float(x.get("price")), to_float(x.get("size"))) for x in b.get("asks") or []]
            bids = [x for x in bids if x[0] is not None]
            asks = [x for x in asks if x[0] is not None]
            bb = max(bids, key=lambda x: x[0]) if bids else (None, None)
            ba = min(asks, key=lambda x: x[0]) if asks else (None, None)
            out[tid] = (bb[0], ba[0], bb[1], ba[1])
    return out


# ----------------------------------------------------------------------------- build rows
def in_window(start_et, date_filter=None, days=None):
    if date_filter and (not start_et or start_et.date().isoformat() != date_filter):
        return False
    now = datetime.now(ET)
    if days is not None:
        if not start_et:
            return False
        # keep matches that started up to 5h ago (live) through `days` ahead
        if not (now - timedelta(hours=5) <= start_et <= now + timedelta(days=days)):
            return False
        return True
    if start_et and start_et < now - _STALE_AFTER:
        return False
    return True


def build_rows(events, date_filter=None, days=None, tour=None):
    rows = []
    tour_filter = (tour or "").strip().lower()
    for ev in events:
        if not is_game_event(ev):
            continue
        ev_tour, tournament = event_meta(ev)
        if tour_filter and ev_tour.lower() != tour_filter:
            continue
        title = game_title(ev.get("title"))
        for m in ev.get("markets") or []:
            if m.get("closed") or m.get("active") is False:
                continue

            q = m.get("question") or ""
            mtype = classify(m)
            if mtype == "other":
                continue

            start = parse_dt(m.get("gameStartTime") or ev.get("startTime") or ev.get("endDate"))
            start_et = start.astimezone(ET) if start else None
            if not in_window(start_et, date_filter, days):
                continue

            outcomes = as_list(m.get("outcomes"))
            prices = as_list(m.get("outcomePrices"))
            tokens = as_list(m.get("clobTokenIds"))
            smt = m.get("sportsMarketType") or ""
            mkt_line = to_float(m.get("line"))

            player = stat = None
            prop_line = None
            if mtype == "player_prop":
                player, stat, prop_line = parse_prop(q)
                player = player or m.get("groupItemTitle")
                stat = stat or smt.replace("_", " ")

            spread_team, spread_line = None, None
            if mtype == "spread":
                sm = SPREAD_Q_RE.search(q)
                if sm:
                    spread_team, spread_line = sm.group("team").strip(), to_float(sm.group("line"))

            total_line = None
            if mtype == "total":
                tm = TOTAL_Q_RE.search(q)
                total_line = mkt_line if mkt_line is not None else (to_float(tm.group("line")) if tm else None)

            for i, outcome in enumerate(outcomes):
                # per-outcome line
                if mtype == "spread":
                    if spread_line is not None and spread_team:
                        same = outcome.lower() in spread_team.lower() or spread_team.lower() in outcome.lower()
                        o_line = spread_line if same else -spread_line
                    elif mkt_line is not None:
                        o_line = mkt_line if i == 0 else -mkt_line
                    else:
                        o_line = None
                elif mtype == "total":
                    o_line = total_line
                elif mtype == "player_prop":
                    o_line = prop_line if prop_line is not None else mkt_line
                else:
                    o_line = None

                rows.append({
                    "game_start_et": start_et.strftime("%Y-%m-%d %H:%M") if start_et else "",
                    "game": title,
                    "market_type": mtype,
                    "period": period_of(smt, q),
                    "sports_market_type": smt,
                    "player": player or "",
                    "stat": stat or "",
                    "outcome": outcome,
                    "line": o_line,
                    "last_price": to_float(prices[i]) if i < len(prices) else None,
                    "bid": None, "ask": None, "mid": None,
                    "bid_size": None, "ask_size": None,
                    "implied_prob": None, "american_odds": "",
                    "liquidity": to_float(m.get("liquidityNum") or m.get("liquidity")),
                    "volume": to_float(m.get("volumeNum") or m.get("volume")),
                    "question": q,
                    "market_slug": m.get("slug") or "",
                    "event_slug": ev.get("slug") or "",
                    "condition_id": m.get("conditionId") or "",
                    "token_id": tokens[i] if i < len(tokens) else "",
                    "tour": ev_tour,
                    "tournament": tournament,
                    "unit": unit_of(mtype, smt, q),
                })
    return rows


def attach_prices(rows, use_clob=True):
    books = fetch_books([r["token_id"] for r in rows]) if use_clob else {}
    for r in rows:
        bid, ask, bsz, asz = books.get(r["token_id"], (None, None, None, None))
        r.update(bid=bid, ask=ask, bid_size=bsz, ask_size=asz)
        if bid is not None and ask is not None:
            r["mid"] = round((bid + ask) / 2, 4)
        r["implied_prob"] = r["mid"] if r["mid"] is not None else r["last_price"]
        # American odds at the price you'd actually pay (best ask); fall back to implied
        r["american_odds"] = fmt_american(american_odds(ask if ask is not None else r["implied_prob"]))
    return rows


# ----------------------------------------------------------------------------- output
_STAT_KEYS = {
    "aces": "aces",
    "ace": "aces",
    "double faults": "double_faults",
    "double_faults": "double_faults",
}
_GAME_SPLIT_RE = re.compile(r"\s+vs\.?\s+", re.I)


def resolve_outdir(cli_outdir: str | None = None) -> str:
    """League output root. ``POLYMARKET_OUTPUT_DIR`` is the props folder used by the runner."""
    if cli_outdir:
        expanded = os.path.expanduser(cli_outdir)
        if os.path.basename(os.path.normpath(expanded)) == "props":
            return os.path.dirname(expanded)
        return expanded
    env_dir = os.environ.get("POLYMARKET_TENNIS_OUTPUT_DIR", "").strip() or os.environ.get(
        "POLYMARKET_OUTPUT_DIR", ""
    ).strip()
    if env_dir:
        expanded = os.path.expanduser(env_dir)
        if os.path.basename(os.path.normpath(expanded)) in ("props", "team"):
            return os.path.dirname(expanded)
        return expanded
    return _DEFAULT_OUTPUT_DIR


def _canon_stat(stat: str | None) -> str | None:
    text = (stat or "").strip().lower().replace("_", " ")
    return _STAT_KEYS.get(text)


def _prop_side(outcome: str | None) -> str | None:
    text = (outcome or "").strip().lower()
    if text in {"yes", "over"} or text.startswith("over"):
        return "over"
    if text in {"no", "under"} or text.startswith("under"):
        return "under"
    return None


def _american_int(raw) -> int | None:
    if raw is None or raw == "":
        return None
    try:
        return int(str(raw).replace("+", "").strip())
    except (TypeError, ValueError):
        return None


def _ask_value(row) -> float | None:
    for key in ("ask", "implied_prob", "last_price", "mid"):
        value = to_float(row.get(key))
        if value is not None:
            return value
    return None


def _side_payload(row) -> dict | None:
    american = _american_int(row.get("american_odds"))
    ask = _ask_value(row)
    if american is None and ask is None:
        return None
    payload = {}
    if american is not None:
        payload["american"] = american
    if ask is not None:
        payload["ask"] = ask
    return payload


def _scheduled_iso(game_start_et: str | None) -> str | None:
    if not game_start_et:
        return None
    try:
        start = datetime.strptime(game_start_et, "%Y-%m-%d %H:%M").replace(tzinfo=ET)
    except ValueError:
        return None
    return start.isoformat()


def _game_teams(title: str) -> tuple[str | None, str | None]:
    parts = [part.strip() for part in _GAME_SPLIT_RE.split(title or "") if part.strip()]
    if len(parts) < 2:
        return None, None
    return parts[0], parts[1]


def _game_base(row) -> dict:
    title = game_title(row.get("game"))
    away, home = _game_teams(title)
    competitors = []
    if away:
        competitors.append({"name": away, "seq": 0})
    if home:
        competitors.append({"name": home, "seq": 1})
    return {
        "event_id": row.get("event_slug") or title,
        "name": title,
        "scheduled": _scheduled_iso(row.get("game_start_et")),
        "status": "not_started",
        "competitors": competitors,
    }


def _evenness(over: dict | None, under: dict | None) -> float:
    over_american = None if over is None else over.get("american")
    under_american = None if under is None else under.get("american")
    if over_american is None and under_american is None:
        return 10_000.0
    left = -110 if over_american is None else int(over_american)
    right = -110 if under_american is None else int(under_american)
    return abs(left + 110) + abs(right + 110)


def _team_market_name(row) -> str:
    """Keep set-unit handicaps and totals off the games spread/total keys."""
    market = str(row.get("market_type") or "")
    unit = str(row.get("unit") or "").strip().lower()
    if unit in {"set", "sets"}:
        if market == "spread":
            return "set_spread"
        if market == "total":
            return "total_sets"
    return market


def build_snapshots(rows) -> tuple[list[dict], list[dict]]:
    """Group scraped rows into Kalshi-shaped props and team snapshots."""
    props_by_game: dict[str, dict] = {}
    team_by_game: dict[str, dict] = {}
    prop_lines: dict[tuple[str, str, str, float], dict] = {}

    for row in rows:
        if (row.get("period") or "MATCH") != "MATCH":
            continue
        game_key = row.get("event_slug") or row.get("game") or ""
        if not game_key:
            continue
        if row.get("market_type") == "player_prop":
            player = (row.get("player") or "").strip()
            stat = _canon_stat(row.get("stat"))
            side = _prop_side(row.get("outcome"))
            line = to_float(row.get("line"))
            payload = _side_payload(row)
            if not player or not stat or side is None or line is None or payload is None:
                continue
            game = props_by_game.setdefault(game_key, {**_game_base(row), "props": []})
            key = (game_key, player, stat, line)
            prop = prop_lines.get(key)
            if prop is None:
                prop = {
                    "player": player,
                    "stat": stat,
                    "line": line,
                    "over": None,
                    "under": None,
                    "is_main": False,
                }
                prop_lines[key] = prop
                game["props"].append(prop)
            prop[side] = payload
        elif row.get("market_type") in TEAM_MARKET_TYPES:
            game = team_by_game.setdefault(
                game_key, {**_game_base(row), "team_markets": {}}
            )
            market = _team_market_name(row)
            payload = _side_payload(row) or {}
            entry = {
                "name": row.get("outcome") or "",
                "american": payload.get("american"),
                "ask": payload.get("ask"),
                "line": to_float(row.get("line")),
                "unit": row.get("unit") or "",
            }
            game["team_markets"].setdefault(market, []).append(entry)

    grouped: dict[tuple[str, str, str], list[dict]] = {}
    for (game_key, player, stat, _line), prop in prop_lines.items():
        grouped.setdefault((game_key, player.casefold(), stat), []).append(prop)
    for group in grouped.values():
        best = min(group, key=lambda prop: (_evenness(prop.get("over"), prop.get("under")), abs(prop["line"])))
        best["is_main"] = True

    props_games = [game for game in props_by_game.values() if game.get("props")]
    team_games = [game for game in team_by_game.values() if game.get("team_markets")]
    return props_games, team_games


def save(rows, outdir):
    """Write player props and match lines into sibling ``props`` and ``team`` folders."""
    from src.scrapers.snapshot_io import team_snapshot_path, write_snapshot

    props_games, team_games = build_snapshots(rows)
    stamp = datetime.now(ET).strftime("%Y-%m-%d_%H%M%S")
    fetched_at = datetime.now(ET).isoformat(timespec="seconds")
    props_dir = os.path.join(outdir, "props")
    os.makedirs(props_dir, exist_ok=True)
    props_path = os.path.join(props_dir, f"polymarket_tennis_{stamp}_props.parquet")
    props_payload = {
        "source": "polymarket",
        "fetched_at": fetched_at,
        "league": "tennis",
        "snapshot_kind": "props",
        "games": props_games,
    }
    team_payload = {
        "source": "polymarket",
        "fetched_at": fetched_at,
        "league": "tennis",
        "snapshot_kind": "team",
        "games": team_games,
    }
    written_props = write_snapshot(props_path, props_payload)
    written_team = write_snapshot(team_snapshot_path(written_props), team_payload)
    from src.odds.ingest import publish_polymarket_snapshots

    publish_polymarket_snapshots(
        props_games,
        team_games,
        league="tennis",
        fetched_at=fetched_at,
    )
    return {"props": str(written_props), "team": str(written_team)}


def print_summary(rows):
    order = {"moneyline": 0, "spread": 1, "total": 2, "player_prop": 3}
    games = {}
    for r in rows:
        games.setdefault((r["game_start_et"], r["game"]), []).append(r)
    for (start, game), rs in sorted(games.items()):
        print(f"\n=== {game}  ({start} ET) ===")
        n_props = sum(1 for r in rs if r["market_type"] == "player_prop")
        for r in sorted(rs, key=lambda x: (order.get(x["market_type"], 9), x["period"], x["player"])):
            if r["market_type"] == "player_prop":
                continue
            line = "" if r["line"] is None else f"{r['line']:+g}" if r["market_type"] == "spread" else f"{r['line']:g}"
            px = r["implied_prob"]
            print(f"  {r['market_type']:<10} {r['period']:<5} {r['outcome']:<22} {line:>7}  "
                  f"p={'' if px is None else f'{px:.3f}':<6} {r['american_odds']:>6}")
        print(f"  + {n_props} player-prop outcome rows")


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Scrape tennis match lines & player props from Polymarket")
    ap.add_argument("--date", help="Only matches on this date (YYYY-MM-DD, US/Eastern)")
    ap.add_argument("--days", type=int, help="Only matches starting within the next N days")
    ap.add_argument("--tour", choices=["atp", "wta", "challenger", "itf"], help="Limit to one tour")
    ap.add_argument("--only", choices=["all", "game_lines", "props"], default="all")
    ap.add_argument("--no-clob", action="store_true", help="Skip live order books (faster)")
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    apply_api_key()
    args.outdir = resolve_outdir(args.outdir)

    tag_desc = f"tag_id={TENNIS_TAG_ID}" if TENNIS_TAG_ID else f"tag_slug={TENNIS_TAG_SLUG}"
    print(f"Fetching tennis events from Gamma ({tag_desc})...")
    events = fetch_tennis_events()
    game_events = [e for e in events if is_game_event(e)]
    print(f"  {len(events)} open tennis events, {len(game_events)} look like matches")

    rows = build_rows(game_events, args.date, args.days, args.tour)
    if args.only == "game_lines":
        rows = [r for r in rows if r["market_type"] in TEAM_MARKET_TYPES]
    elif args.only == "props":
        rows = [r for r in rows if r["market_type"] == "player_prop"]

    if not rows:
        print("No matching markets found.")
        return

    print(f"Pricing {len(rows)} outcomes{' (Gamma prices only)' if args.no_clob else ' via CLOB order books'}...")
    attach_prices(rows, use_clob=not args.no_clob)

    if not args.quiet:
        print_summary(rows)

    written = save(rows, args.outdir)
    counts = {}
    for r in rows:
        counts[r["market_type"]] = counts.get(r["market_type"], 0) + 1
    print(f"\nSaved {len(rows)} rows")
    for kind in ("props", "team"):
        path = written.get(kind)
        if path:
            print(f"  {kind}: {path}")
    print("Breakdown:", ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))


if __name__ == "__main__":
    main()
