"""Kalshi NBA scraper — full-game team lines and player props.

Writes the same two snapshots as the other exchange books (Novig, ProphetX):
one props file and one team file. Futures, awards, and period markets are
not requested. Quotes are the executable ask, converted to American odds.
"""

from __future__ import annotations

import argparse
import base64
import logging
import os
import re
import time
from collections.abc import Collection
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, padding
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

try:
    from .paths import ensure_repo_on_path
except ImportError:  # python nba_kalshi.py from this directory
    from paths import ensure_repo_on_path

_ROOT = str(ensure_repo_on_path(__file__))
from src.scrapers.game_clock import game_has_started  # noqa: E402

_DEFAULT_OUTPUT_DIR = os.path.join(_ROOT, "data", "props", "kalshi", "nba", "props")
_OUTPUT_TZ = ZoneInfo("America/Los_Angeles")


def repo_dotenv_path() -> str:
    """Repo-root ``.env``, where ``KALSHI_API_KEY_ID`` and ``KALSHI_PRIVATE_KEY`` live."""
    return os.path.join(_ROOT, ".env")


def load_repo_env() -> None:
    load_dotenv(repo_dotenv_path())


def credentials() -> tuple[str, str]:
    """Return ``(KALSHI_API_KEY_ID, KALSHI_PRIVATE_KEY)`` after loading the repo ``.env``."""
    load_repo_env()
    key_id = os.getenv("KALSHI_API_KEY_ID", "").strip().strip("'").strip('"')
    private_key = os.getenv("KALSHI_PRIVATE_KEY", "").strip()
    return key_id, private_key


load_repo_env()

BASE_URL = "https://api.elections.kalshi.com"
API_PREFIX = "/trade-api/v2"

# Full-game team lines, then the player props Novig/ProphetX keep.
TEAM_SERIES: dict[str, str] = {
    "KXNBAGAME": "moneyline",
    "KXNBASPREAD": "spread",
    "KXNBATOTAL": "total",
}
PROP_SERIES: dict[str, str] = {
    "KXNBAPTS": "points",
    "KXNBAREB": "rebounds",
    "KXNBAAST": "assists",
    "KXNBA3PT": "three_pointers_made",
    "KXNBABLK": "blocks",
    "KXNBASTL": "steals",
    "KXNBASTOCK": "steals_blocks",
    "KXNBAPRA": "points_rebounds_assists",
    "KXNBAPA": "points_assists",
    "KXNBAPR": "points_rebounds",
    "KXNBAARA": "rebounds_assists",
}

_SPREAD_POINTS = re.compile(
    r"^(?P<team>.+?) wins by over \d+(?:\.\d+)? points?\??$",
    re.IGNORECASE,
)
_SPREAD_MARGIN = re.compile(
    r"^Will (?P<team>.+?) win at least \d+(?:\.\d+)? more (?:games|sets) than .+\??$",
    re.IGNORECASE,
)


def line_series() -> list[str]:
    """Series tickers that are full-game team lines or player prop lines."""
    return list(TEAM_SERIES) + list(PROP_SERIES)


def output_filename(league: str, now: datetime, *, kind: str) -> str:
    stamp = now.astimezone(_OUTPUT_TZ).strftime("%Y-%m-%d_%H%M%S")
    return f"kalshi_{league.strip().lower()}_{stamp}_{kind}.parquet"


def team_output_path(props_path: str) -> str:
    from src.scrapers.snapshot_io import team_snapshot_path

    return str(team_snapshot_path(props_path))


def resolve_props_output_path(
    *,
    now: datetime | None = None,
    out: str | None = None,
    league: str = "nba",
    default_dir: str | None = None,
    output_env: str = "KALSHI_OUTPUT",
    output_dir_env: str = "KALSHI_OUTPUT_DIR",
) -> str:
    when = now or datetime.now(_OUTPUT_TZ)
    env_file = (out or os.environ.get(output_env, "")).strip()
    env_dir = os.environ.get(output_dir_env, "").strip()
    name = output_filename(league, when, kind="props")
    if env_file:
        expanded = os.path.expanduser(env_file)
        if expanded.lower().endswith((".json", ".parquet")) and not os.path.isdir(expanded):
            from src.scrapers.snapshot_io import parquet_path

            return str(parquet_path(expanded))
        os.makedirs(expanded, exist_ok=True)
        return os.path.join(expanded, name)
    base = env_dir or default_dir or _DEFAULT_OUTPUT_DIR
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, name)


def load_private_key(value: str):
    """Load a PEM file, PEM text, or base64 PKCS#8 private key."""
    text = value.strip().strip("'").strip('"')
    if "-----BEGIN" in text:
        return serialization.load_pem_private_key(text.encode(), password=None)

    path = Path(text).expanduser()
    if path.is_file():
        return serialization.load_pem_private_key(path.read_bytes(), password=None)

    compact = "".join(text.split())
    try:
        der = base64.b64decode(compact, validate=True)
    except Exception:
        der = b""
    if der.startswith(b"\x30"):
        try:
            return serialization.load_der_private_key(der, password=None)
        except ValueError:
            pass

    looks_like_path = text.endswith(".pem") or text.startswith(("/", ".", "~")) or "\\" in text
    if looks_like_path:
        raise FileNotFoundError(f"Kalshi private key file not found: {text}")
    raise ValueError(
        "KALSHI_PRIVATE_KEY must be a PEM file path, PEM text, or base64 PKCS#8 private key"
    )


class KalshiClient:
    """Signed Trade API client. Market lists are public; this is the 401 fallback."""

    def __init__(self, key_id: str, key_path: str) -> None:
        self.key_id = key_id
        self.private_key = load_private_key(key_path)
        self.session = requests.Session()

    def _sign(self, ts_ms: str, method: str, path: str) -> str:
        msg = f"{ts_ms}{method}{path}".encode()
        if isinstance(self.private_key, ed25519.Ed25519PrivateKey):
            sig = self.private_key.sign(msg)
        else:
            sig = self.private_key.sign(
                msg,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.DIGEST_LENGTH,
                ),
                hashes.SHA256(),
            )
        return base64.b64encode(sig).decode()

    def get(self, endpoint: str, params: dict[str, Any] | None = None, retries: int = 5) -> Any:
        path = API_PREFIX + endpoint
        last_status: int | None = None
        for attempt in range(retries):
            ts = str(int(time.time() * 1000))
            headers = {
                "KALSHI-ACCESS-KEY": self.key_id,
                "KALSHI-ACCESS-TIMESTAMP": ts,
                "KALSHI-ACCESS-SIGNATURE": self._sign(ts, "GET", path),
            }
            response = self.session.get(
                BASE_URL + path, headers=headers, params=params, timeout=20
            )
            last_status = response.status_code
            if response.status_code == 429 and attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            response.raise_for_status()
            return response.json()
        raise RuntimeError(f"Kalshi {endpoint} failed (status {last_status})")


def probability_to_american(prob: float) -> int | None:
    """Match Novig: price in (0, 1) becomes an American quote."""
    if prob <= 0.0 or prob >= 1.0:
        return None
    if abs(prob - 0.5) < 1e-12:
        return -100
    if prob > 0.5:
        return int(round(-100.0 * prob / (1.0 - prob)))
    return int(round(100.0 * (1.0 - prob) / prob))


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _series_and_game(event_ticker: str) -> tuple[str, str] | None:
    if "-" not in event_ticker:
        return None
    series, game = event_ticker.split("-", 1)
    if not series or not game:
        return None
    return series, game


def _market_kind(
    series: str,
    *,
    team_series: dict[str, str] | None = None,
    prop_series: dict[str, str] | None = None,
) -> tuple[str, str] | None:
    teams = TEAM_SERIES if team_series is None else team_series
    props = PROP_SERIES if prop_series is None else prop_series
    if series in teams:
        return "team", teams[series]
    if series in props:
        return "prop", props[series]
    return None


def _ask_quote(market: dict[str, Any], side: str) -> dict[str, Any] | None:
    price = _as_float(market.get(f"{side}_ask_dollars"))
    if price is None or price <= 0.0 or price >= 1.0:
        return None
    american = probability_to_american(price)
    if american is None:
        return None
    size = _as_float(market.get(f"{side}_ask_size_fp"))
    stake = round(size * price, 2) if size is not None and size > 0 else None
    # `ask` is the executable probability. American is only the rounded display
    # price, so the odds store can keep price_prob without another request.
    return {"american": american, "stake": stake, "ask": price}


def _evenness(market: dict[str, Any]) -> float:
    for key in ("yes_ask_dollars", "yes_bid_dollars"):
        price = _as_float(market.get(key))
        if price is not None and 0.0 < price < 1.0:
            return abs(price - 0.5)
    return float("inf")


def _team_id(market: dict[str, Any]) -> str | None:
    strike = market.get("custom_strike")
    if not isinstance(strike, dict):
        return None
    team = (
        strike.get("basketball_team")
        or strike.get("football_team")
        or strike.get("tennis_competitor")
    )
    return str(team) if team else None


def _player_name(market: dict[str, Any]) -> str:
    title = str(market.get("title") or market.get("yes_sub_title") or "")
    player, sep, _rest = title.partition(":")
    if not sep:
        return ""
    return player.strip()


def _spread_team(market: dict[str, Any]) -> str:
    title = str(market.get("title") or market.get("yes_sub_title") or "").strip()
    for pattern in (_SPREAD_POINTS, _SPREAD_MARGIN):
        match = pattern.match(title)
        if match:
            return match.group("team").strip()
    return ""


def _line_value(market: dict[str, Any]) -> float | None:
    return _as_float(market.get("floor_strike"))


def _side_row(
    *,
    name: str,
    quote: dict[str, Any] | None,
    line: float | None,
    competitor_id: str | None = None,
) -> dict[str, Any] | None:
    if not name or quote is None:
        return None
    return {
        "name": name,
        "competitor_id": competitor_id,
        "american": quote["american"],
        "line": line,
        "stake": quote["stake"],
        "ask": quote["ask"],
    }


def _pick_main(markets: list[dict[str, Any]]) -> dict[str, Any] | None:
    usable = [market for market in markets if _evenness(market) != float("inf")]
    if not usable:
        return None
    return min(usable, key=_evenness)


def _moneyline_rows(markets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for market in markets:
        name = str(market.get("yes_sub_title") or "").strip()
        row = _side_row(
            name=name,
            quote=_ask_quote(market, "yes"),
            line=None,
            competitor_id=_team_id(market),
        )
        if row is not None:
            rows.append(row)
    return rows


def _opponent_name(team: str, moneyline: list[dict[str, Any]]) -> str:
    names = [
        str(market.get("yes_sub_title") or "").strip()
        for market in moneyline
        if str(market.get("yes_sub_title") or "").strip()
    ]
    others = [name for name in names if name.casefold() != team.casefold()]
    if len(others) == 1:
        return others[0]
    return ""


def _spread_rows(
    markets: list[dict[str, Any]],
    moneyline: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    parsed = [market for market in markets if _spread_team(market) and _line_value(market) is not None]
    chosen = _pick_main(parsed)
    if chosen is None:
        return []
    team = _spread_team(chosen)
    line = _line_value(chosen)
    if line is None:
        return []
    opponent = _opponent_name(team, moneyline)
    rows: list[dict[str, Any]] = []
    yes = _side_row(
        name=team,
        quote=_ask_quote(chosen, "yes"),
        line=-line,
        competitor_id=_team_id(chosen),
    )
    no = _side_row(
        name=opponent,
        quote=_ask_quote(chosen, "no"),
        line=line,
        competitor_id=None,
    )
    if yes is not None:
        rows.append(yes)
    if no is not None:
        rows.append(no)
    return rows


def _total_rows(markets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    parsed = [market for market in markets if _line_value(market) is not None]
    chosen = _pick_main(parsed)
    if chosen is None:
        return []
    line = _line_value(chosen)
    if line is None:
        return []
    label = str(line)
    rows: list[dict[str, Any]] = []
    over = _side_row(name=f"Over {label}", quote=_ask_quote(chosen, "yes"), line=line)
    under = _side_row(name=f"Under {label}", quote=_ask_quote(chosen, "no"), line=line)
    if over is not None:
        rows.append(over)
    if under is not None:
        rows.append(under)
    return rows


def _prop_rows(markets: list[dict[str, Any]], stat: str) -> list[dict[str, Any]]:
    grouped: dict[str, list[tuple[dict[str, Any], float]]] = {}
    rows: list[dict[str, Any]] = []
    for market in markets:
        player = _player_name(market)
        line = _line_value(market)
        if not player or line is None:
            continue
        over = _ask_quote(market, "yes")
        under = _ask_quote(market, "no")
        if over is None and under is None:
            continue
        row = {
            "player": player,
            "stat": stat,
            "line": line,
            "over": over,
            "under": under,
            "market_id": str(market.get("ticker") or ""),
            "sub_type": stat,
            "is_main": False,
        }
        rows.append(row)
        grouped.setdefault(player.casefold(), []).append((row, _evenness(market)))
    for group in grouped.values():
        best, _score = min(group, key=lambda item: item[1])
        best["is_main"] = True
    return rows


def _game_started(markets: list[dict[str, Any]], *, now: datetime | None) -> bool:
    start = None
    status = None
    for market in markets:
        if start is None and market.get("occurrence_datetime"):
            start = market.get("occurrence_datetime")
        if status is None and market.get("status"):
            status = market.get("status")
    return game_has_started(start, status=None if status is None else str(status), now=now)


def build_game_snapshots(
    markets: list[dict[str, Any]],
    *,
    now: datetime | None = None,
    team_series: dict[str, str] | None = None,
    prop_series: dict[str, str] | None = None,
    moneyline_series: str | Collection[str] = "KXNBAGAME",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Group allowlisted markets into props games and team-line games.

    Games that have already started are omitted. Anything outside the team-line
    and prop series (futures, awards, halves) is ignored.
    """
    teams = TEAM_SERIES if team_series is None else team_series
    props_map = PROP_SERIES if prop_series is None else prop_series
    by_game: dict[str, dict[str, list[dict[str, Any]]]] = {}
    order: list[str] = []
    for market in markets:
        if not isinstance(market, dict):
            continue
        parsed = _series_and_game(str(market.get("event_ticker") or ""))
        if parsed is None:
            continue
        series, game = parsed
        kind = _market_kind(series, team_series=teams, prop_series=props_map)
        if kind is None:
            continue
        bucket, key = kind
        slot = f"{bucket}:{key}"
        if game not in by_game:
            by_game[game] = {}
            order.append(game)
        by_game[game].setdefault(slot, []).append(market)

    props_games: list[dict[str, Any]] = []
    team_games: list[dict[str, Any]] = []
    dropped = 0
    for game in order:
        grouped = by_game[game]
        flat = [market for group in grouped.values() for market in group]
        if _game_started(flat, now=now):
            dropped += 1
            continue
        base = _game_base(game, flat, moneyline_series=moneyline_series)
        moneyline = grouped.get("team:moneyline", [])
        team_markets: dict[str, Any] = {}
        ml_rows = _moneyline_rows(moneyline)
        if ml_rows:
            team_markets["moneyline"] = ml_rows
        spread_rows = _spread_rows(grouped.get("team:spread", []), moneyline)
        if spread_rows:
            team_markets["spread"] = spread_rows
        total_rows = _total_rows(grouped.get("team:total", []))
        if total_rows:
            team_markets["total"] = total_rows
        set_spread_rows = _spread_rows(grouped.get("team:set_spread", []), moneyline)
        if set_spread_rows:
            team_markets["set_spread"] = set_spread_rows
        total_sets_rows = _total_rows(grouped.get("team:total_sets", []))
        if total_sets_rows:
            team_markets["total_sets"] = total_sets_rows
        props: list[dict[str, Any]] = []
        seen_stats: set[str] = set()
        for stat in props_map.values():
            if stat in seen_stats:
                continue
            seen_stats.add(stat)
            props.extend(_prop_rows(grouped.get(f"prop:{stat}", []), stat))
        if team_markets:
            team_games.append({**base, "team_markets": team_markets})
        if props:
            props_games.append({**base, "props": props})
    if dropped:
        logger.info("Skipping %s Kalshi game(s) that already started", dropped)
    return props_games, team_games


def _moneyline_series_set(moneyline_series: str | Collection[str]) -> frozenset[str]:
    if isinstance(moneyline_series, str):
        return frozenset({moneyline_series})
    return frozenset(moneyline_series)


def _game_base(
    game: str,
    markets: list[dict[str, Any]],
    *,
    moneyline_series: str | Collection[str] = "KXNBAGAME",
) -> dict[str, Any]:
    names: list[str] = []
    ids: list[str | None] = []
    scheduled = None
    allowed_moneylines = _moneyline_series_set(moneyline_series)
    for market in markets:
        if scheduled is None and market.get("occurrence_datetime"):
            scheduled = market.get("occurrence_datetime")
        series = _series_and_game(str(market.get("event_ticker") or ""))
        if series is None or series[0] not in allowed_moneylines:
            continue
        name = str(market.get("yes_sub_title") or "").strip()
        if name and name not in names:
            names.append(name)
            ids.append(_team_id(market))
    competitors = [
        {"id": team_id, "name": name, "seq": index}
        for index, (name, team_id) in enumerate(zip(names, ids))
    ]
    title = " vs ".join(names) if names else game
    return {
        "event_id": game,
        "name": title,
        "scheduled": scheduled,
        "status": "not_started",
        "competitors": competitors,
    }


def _payload_base(*, fetched_at: str, league: str = "nba") -> dict[str, Any]:
    return {
        "source": "kalshi",
        "fetched_at": fetched_at,
        "league": league,
    }


def write_snapshots(
    props_games: list[dict[str, Any]],
    team_games: list[dict[str, Any]],
    *,
    props_path: str,
    league: str = "nba",
) -> tuple[str, str]:
    from src.scrapers.snapshot_io import write_snapshot

    fetched_at = datetime.now(_OUTPUT_TZ).isoformat(timespec="seconds")
    base = _payload_base(fetched_at=fetched_at, league=league)
    props_payload = {**base, "snapshot_kind": "props", "games": props_games}
    team_payload = {**base, "snapshot_kind": "team", "games": team_games}
    team_path = team_output_path(props_path)
    written_props = write_snapshot(props_path, props_payload)
    written_team = write_snapshot(team_path, team_payload)
    from src.odds.ingest import publish_kalshi_snapshots

    publish_kalshi_snapshots(
        props_games,
        team_games,
        league=league,
        fetched_at=fetched_at,
    )
    return str(written_props), str(written_team)


def _public_get(
    session: requests.Session,
    endpoint: str,
    params: dict[str, Any] | None = None,
    *,
    retries: int = 5,
) -> Any | None:
    """GET a public Kalshi path. Returns None when the call needs a signed client."""
    url = BASE_URL + API_PREFIX + endpoint
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            response = session.get(url, params=params, timeout=20)
        except requests.RequestException as exc:
            last_error = exc
            if attempt + 1 >= retries:
                break
            time.sleep(0.5 * (attempt + 1))
            continue
        if response.status_code == 401:
            return None
        if response.status_code == 429 and attempt + 1 < retries:
            time.sleep(1.5 * (attempt + 1))
            continue
        try:
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            if attempt + 1 >= retries:
                break
            time.sleep(0.5 * (attempt + 1))
    assert last_error is not None
    raise last_error


def _signed_client() -> KalshiClient | None:
    key_id, private_key = credentials()
    if not key_id or not private_key or key_id == "YOUR_API_KEY_ID":
        return None
    return KalshiClient(key_id, private_key)


def fetch_series_markets(
    session: requests.Session,
    series: str,
    *,
    status: str = "open",
    client: KalshiClient | None = None,
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"series_ticker": series, "status": status, "limit": 1000}
    out: list[dict[str, Any]] = []
    while True:
        data = _public_get(session, "/markets", params)
        if data is None:
            if client is None:
                raise RuntimeError(
                    f"Kalshi {series} requires API credentials and none are configured"
                )
            data = client.get("/markets", params)
        if not isinstance(data, dict):
            raise ValueError(f"Kalshi {series} returned {type(data).__name__}")
        batch = data.get("markets") or []
        if not isinstance(batch, list):
            raise ValueError(f"Kalshi {series} markets payload is not a list")
        out.extend(market for market in batch if isinstance(market, dict))
        cursor = data.get("cursor")
        if not cursor:
            break
        params["cursor"] = cursor
    return out


def fetch_line_markets(
    session: requests.Session,
    *,
    status: str = "open",
    client: KalshiClient | None = None,
    series: list[str] | None = None,
) -> list[dict[str, Any]]:
    markets: list[dict[str, Any]] = []
    failures: list[str] = []
    tickers = line_series() if series is None else series
    for ticker in tickers:
        try:
            batch = fetch_series_markets(session, ticker, status=status, client=client)
        except Exception as exc:
            logger.error("Kalshi %s failed: %s", ticker, exc)
            failures.append(ticker)
            continue
        logger.info("Kalshi %s: %s markets", ticker, len(batch))
        markets.extend(batch)
    if failures and not markets:
        raise RuntimeError("Kalshi line series failed: " + ", ".join(failures))
    return markets


def run(*, status: str = "open", max_markets: int = 0, out: str | None = None) -> int:
    from src.scrapers.stage_report import StageReport, stage_timer

    logging.basicConfig(
        level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO),
        format="[%(levelname)-8s] %(name)s: %(message)s",
    )
    report = StageReport(book="kalshi", league="nba")
    session = requests.Session()
    client = _signed_client()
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
    parser = argparse.ArgumentParser(description="Kalshi NBA team lines and player props")
    parser.add_argument(
        "--out",
        default=None,
        help="Props snapshot path or directory (team file is written beside it)",
    )
    parser.add_argument("--max-markets", type=int, default=0, help="0 = no limit")
    parser.add_argument("--status", default="open")
    args = parser.parse_args()
    raise SystemExit(
        run(status=args.status, max_markets=args.max_markets, out=args.out)
    )


if __name__ == "__main__":
    main()
