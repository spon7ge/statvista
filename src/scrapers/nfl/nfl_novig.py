"""Novig NFL scraper — public REST events + allowlisted GraphQL markets.

Hasura rejects ad-hoc queries (`query is not allowed`). Event IDs come from
`GET /nbx/v1/trading/NFL/page`; markets use the same EventMarkets_Query as NBA.

After writing Parquet snapshots, upserts to odds.player_props / odds.team_lines
unless NOVIG_SKIP_DB is set.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import time
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

import requests

logger = logging.getLogger(__name__)

GRAPHQL_URL = "https://api.novig.us/v1/graphql"
REST_BASE = "https://api.novig.us/nbx/v1"
TRADING_PAGE_URL = f"{REST_BASE}/trading/NFL/page"

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/148.0.7778.280 Safari/537.36"
    ),
    "Accept": "application/json",
    "Content-Type": "application/json",
    "Origin": "https://novig.com",
    "Referer": "https://novig.com/",
}

_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))
        )
    )
)

if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from src.scrapers.game_clock import game_has_started  # noqa: E402
from src.scrapers.nba.nba_novig import (  # noqa: E402
    EVENT_MARKETS_OPERATION,
    _EVENT_MARKETS_QUERY,
    _MARKET_VISIBLE_WHERE,
)

_DEFAULT_OUTPUT_DIR = os.path.join(
    _ROOT,
    "data",
    "props",
    "novig",
    "nfl",
    "props",
)

_OUTPUT_TZ = ZoneInfo("America/Los_Angeles")

PROP_TYPE_TO_STAT: dict[str, str] = {
    "PASSING_YARDS": "passing_yards",
    "PASSING_TOUCHDOWNS": "passing_touchdowns",
    "PASSING_TDS": "passing_touchdowns",
    "PASSING_COMPLETIONS": "passing_completions",
    "PASSING_ATTEMPTS": "passing_attempts",
    "PASSING_INTERCEPTIONS": "interceptions",
    "INTERCEPTIONS": "interceptions",
    "INTERCEPTIONS_THROWN": "interceptions",
    "PASSING_AND_RUSHING_YARDS": "passing_rushing_yards",
    "LONGEST_COMPLETION": "longest_completion",
    "TOUCHDOWNS": "touchdowns",
    "RUSHING_YARDS": "rushing_yards",
    "RUSHING_ATTEMPTS": "rushing_attempts",
    "RUSH_ATTEMPTS": "rushing_attempts",
    "RECEIVING_YARDS": "receiving_yards",
    "RECEPTIONS": "receptions",
    "RUSHING_RECEIVING_YARDS": "rushing_receiving_yards",
    "RUSHING_AND_RECEIVING_YARDS": "rushing_receiving_yards",
    "LONGEST_RECEPTION": "longest_reception",
    "LONGEST_RUSH": "longest_rush",
    "KICKING_POINTS": "kicking_points",
    "FIELD_GOALS_MADE": "field_goals_made",
    "EXTRA_POINTS_MADE": "extra_points_made",
    "DEFENSIVE_SACKS": "sacks",
    "SACKS": "sacks",
    "TACKLES_ASSISTS": "tackles_assists",
}

_STATUS_MAP = {
    "OPEN_INGAME": "live",
    "OPEN_PREGAME": "not_started",
}

_SPREAD_LINE_RE = re.compile(
    r"([+-]?\d+(?:\.\d+)?)\s*$"
)

def output_filename(
    league: str,
    now: datetime,
    *,
    kind: str,
) -> str:
    if kind not in ("props", "team"):
        raise ValueError(
            f"kind must be 'props' or 'team', got {kind!r}"
        )

    stamp = now.astimezone(_OUTPUT_TZ).strftime(
        "%Y-%m-%d_%H%M%S"
    )

    return (
        f"novig_{league.strip().lower()}_"
        f"{stamp}_{kind}.parquet"
    )

def team_output_path(props_path: str) -> str:
    from src.scrapers.snapshot_io import team_snapshot_path

    return str(team_snapshot_path(props_path))

def resolve_props_output_path(
    *,
    now: datetime | None = None,
) -> str:
    when = now or datetime.now(_OUTPUT_TZ)

    env_file = os.environ.get(
        "NOVIG_OUTPUT",
        "",
    ).strip()

    env_dir = os.environ.get(
        "NOVIG_OUTPUT_DIR",
        "",
    ).strip()

    name = output_filename(
        "nfl",
        when,
        kind="props",
    )

    if env_file:
        expanded = os.path.expanduser(env_file)

        if (
            expanded.lower().endswith((".json", ".parquet"))
            and not os.path.isdir(expanded)
        ):
            from src.scrapers.snapshot_io import parquet_path

            return str(parquet_path(expanded))

        os.makedirs(expanded, exist_ok=True)
        return os.path.join(expanded, name)

    base = env_dir or _DEFAULT_OUTPUT_DIR
    os.makedirs(base, exist_ok=True)

    return os.path.join(base, name)

def probability_to_american(
    prob: float,
) -> int | None:
    if prob <= 0.0 or prob >= 1.0:
        return None

    if abs(prob - 0.5) < 1e-12:
        return -100

    if prob > 0.5:
        return int(
            round(
                -100.0
                * prob
                / (1.0 - prob)
            )
        )

    return int(
        round(
            100.0
            * (1.0 - prob)
            / prob
        )
    )

def qty_cents_to_stake_dollars(
    qty: float | int | None,
) -> float | None:
    if qty is None:
        return None

    try:
        cents = float(qty)
    except (TypeError, ValueError):
        return None

    if cents <= 0:
        return None

    return cents / 100.0

def outcome_quote(
    outcome: dict[str, Any],
    opposite: dict[str, Any] | None,
) -> dict[str, int | float | None] | None:
    raw = outcome.get("available")

    if raw is None:
        return None

    try:
        prob = float(raw)
    except (TypeError, ValueError):
        return None

    american = probability_to_american(prob)

    if american is None:
        return None

    stake: float | None = None

    if opposite:
        total = 0.0

        for order in opposite.get("orders") or []:
            if not isinstance(order, dict):
                continue

            status = str(
                order.get("status") or "OPEN"
            ).upper()

            if status != "OPEN":
                continue

            part = qty_cents_to_stake_dollars(
                order.get("qty")
            )

            if part is not None:
                total += part

        if total > 0:
            stake = total

    return {
        "american": american,
        "stake": stake,
    }

def _outcome_side(
    description: str,
) -> str | None:
    lower = str(description).strip().lower()

    if lower.startswith("over"):
        return "over"

    if lower.startswith("under"):
        return "under"

    return None

def _outcome_available(
    outcome: dict[str, Any],
) -> float | None:
    raw = outcome.get("available")

    if raw is None:
        return None

    try:
        return float(raw)
    except (TypeError, ValueError):
        return None

def _market_outcomes(
    market: dict[str, Any],
) -> list[dict[str, Any]]:
    outcomes = market.get("outcomes") or []

    return [
        outcome
        for outcome in outcomes
        if isinstance(outcome, dict)
    ]

def _prop_evenness_score(
    over_outcome: dict[str, Any] | None,
    under_outcome: dict[str, Any] | None,
) -> float:
    over_available = (
        _outcome_available(over_outcome)
        if over_outcome
        else None
    )

    under_available = (
        _outcome_available(under_outcome)
        if under_outcome
        else None
    )

    if over_available is None:
        over_available = 1.0

    if under_available is None:
        under_available = 1.0

    return (
        abs(over_available - 0.5)
        + abs(under_available - 0.5)
    )

def extract_props(
    markets: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    grouped: dict[
        tuple[Any, str],
        list[tuple[dict[str, Any], float]],
    ] = {}

    for market in markets:
        if not isinstance(market, dict):
            continue

        player = market.get("player")

        if not isinstance(player, dict):
            continue

        market_type = str(
            market.get("type") or ""
        ).upper()

        stat = PROP_TYPE_TO_STAT.get(market_type)

        if stat is None:
            logger.debug(
                "Skipping unsupported NFL player market "
                "type=%s description=%s",
                market_type,
                market.get("description"),
            )
            continue

        try:
            line = float(market.get("strike"))
        except (TypeError, ValueError):
            continue

        over_outcome: dict[str, Any] | None = None
        under_outcome: dict[str, Any] | None = None

        for outcome in _market_outcomes(market):
            side = _outcome_side(
                str(
                    outcome.get("description")
                    or ""
                )
            )

            if side == "over":
                over_outcome = outcome
            elif side == "under":
                under_outcome = outcome

        over_quote = (
            outcome_quote(
                over_outcome,
                under_outcome,
            )
            if over_outcome
            else None
        )

        under_quote = (
            outcome_quote(
                under_outcome,
                over_outcome,
            )
            if under_outcome
            else None
        )

        if over_quote is None and under_quote is None:
            continue

        player_key = (
            player.get("id")
            or player.get("name")
            or player.get("full_name")
        )

        row: dict[str, Any] = {
            "player": str(
                player.get("name")
                or player.get("full_name")
                or ""
            ),
            "stat": stat,
            "line": line,
            "over": over_quote,
            "under": under_quote,
            "market_id": str(
                market.get("id") or ""
            ),
            "sub_type": market_type.lower(),
            "is_main": False,
        }

        rows.append(row)

        score = _prop_evenness_score(
            over_outcome,
            under_outcome,
        )

        grouped.setdefault(
            (player_key, stat),
            [],
        ).append((row, score))

    for group in grouped.values():
        if len(group) == 1:
            group[0][0]["is_main"] = True
            continue

        best_row, _ = min(
            group,
            key=lambda item: item[1],
        )

        best_row["is_main"] = True

    return rows

def _map_status(raw: str) -> str:
    if raw in _STATUS_MAP:
        return _STATUS_MAP[raw]

    return raw.lower() if raw else ""

def normalize_event(
    event: dict[str, Any],
) -> dict[str, Any]:
    game = (
        event.get("game")
        if isinstance(event.get("game"), dict)
        else {}
    )

    home = (
        game.get("homeTeam")
        if isinstance(game.get("homeTeam"), dict)
        else {}
    )

    away = (
        game.get("awayTeam")
        if isinstance(game.get("awayTeam"), dict)
        else {}
    )

    competitors: list[dict[str, Any]] = []

    if home:
        competitors.append(
            {
                "id": home.get("id"),
                "name": home.get("name"),
                "seq": 0,
            }
        )

    if away:
        competitors.append(
            {
                "id": away.get("id"),
                "name": away.get("name"),
                "seq": 1,
            }
        )

    return {
        "event_id": event.get("id"),
        "name": event.get("description"),
        "scheduled": game.get("scheduled_start"),
        "status": _map_status(
            str(event.get("status") or "")
        ),
        "competitors": competitors,
    }

def _both_sides_available(
    market: dict[str, Any],
) -> bool:
    outcomes = _market_outcomes(market)

    if len(outcomes) < 2:
        return False

    return all(
        _outcome_available(outcome) is not None
        for outcome in outcomes[:2]
    )

def _evenness_score(
    market: dict[str, Any],
) -> float:
    outcomes = _market_outcomes(market)

    if len(outcomes) < 2:
        return float("inf")

    first = _outcome_available(outcomes[0])
    second = _outcome_available(outcomes[1])

    if first is None or second is None:
        return float("inf")

    return (
        abs(first - 0.5)
        + abs(second - 0.5)
    )

def pick_main_spread(
    markets: list[dict[str, Any]],
) -> dict[str, Any] | None:
    candidates = [
        market
        for market in markets
        if (
            isinstance(market, dict)
            and market.get("type") == "SPREAD"
            and _both_sides_available(market)
        )
    ]

    if not candidates:
        return None

    return min(
        candidates,
        key=_evenness_score,
    )

def pick_main_total(
    markets: list[dict[str, Any]],
) -> dict[str, Any] | None:
    candidates = [
        market
        for market in markets
        if (
            isinstance(market, dict)
            and market.get("type") == "TOTAL"
            and _both_sides_available(market)
        )
    ]

    if not candidates:
        return None

    return min(
        candidates,
        key=_evenness_score,
    )

def _competitor_id_for_outcome(
    description: str,
    competitors: list[dict[str, Any]] | None,
) -> Any:
    if not competitors:
        return None

    normalized_description = description.strip().lower()

    for competitor in competitors:
        name = str(
            competitor.get("name") or ""
        ).strip()

        if normalized_description == name.lower():
            return competitor.get("id")

        if normalized_description.startswith(
            name.lower()
        ):
            return competitor.get("id")

    return None

def _line_from_spread_outcome(
    description: str,
    strike: float | None,
) -> float | None:
    match = _SPREAD_LINE_RE.search(
        str(description).strip()
    )

    if match:
        try:
            return float(match.group(1))
        except ValueError:
            pass

    if strike is not None:
        return float(strike)

    return None

def _side_row(
    outcome: dict[str, Any],
    opposite: dict[str, Any],
    *,
    line: float | None = None,
    competitors: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    quote = outcome_quote(
        outcome,
        opposite,
    )

    if quote is None:
        return None

    description = str(
        outcome.get("description") or ""
    )

    return {
        "name": description,
        "competitor_id": _competitor_id_for_outcome(
            description,
            competitors,
        ),
        "american": quote["american"],
        "line": line,
        "stake": quote["stake"],
    }

def _rows_from_outcomes(
    market: dict[str, Any],
    *,
    line_for_outcome: Any | None = None,
    competitors: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    outcomes = _market_outcomes(market)

    if len(outcomes) < 2:
        return []

    rows: list[dict[str, Any]] = []

    for index, outcome in enumerate(outcomes[:2]):
        opposite = outcomes[1 - index]
        line: float | None = None

        if line_for_outcome is not None:
            line = line_for_outcome(
                outcome,
                market,
            )

        row = _side_row(
            outcome,
            opposite,
            line=line,
            competitors=competitors,
        )

        if row is not None:
            rows.append(row)

    return rows

def _moneyline_rows(
    market: dict[str, Any],
    *,
    competitors: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    return _rows_from_outcomes(
        market,
        competitors=competitors,
    )

def _spread_rows(
    market: dict[str, Any],
    *,
    competitors: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    strike_raw = market.get("strike")

    try:
        strike = (
            float(strike_raw)
            if strike_raw is not None
            else None
        )
    except (TypeError, ValueError):
        strike = None

    def line_for_outcome(
        outcome: dict[str, Any],
        _market: dict[str, Any],
    ) -> float | None:
        return _line_from_spread_outcome(
            str(
                outcome.get("description")
                or ""
            ),
            strike,
        )

    return _rows_from_outcomes(
        market,
        line_for_outcome=line_for_outcome,
        competitors=competitors,
    )

def _total_rows(
    market: dict[str, Any],
    *,
    competitors: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    strike_raw = market.get("strike")

    try:
        line = (
            float(strike_raw)
            if strike_raw is not None
            else None
        )
    except (TypeError, ValueError):
        line = None

    def line_for_outcome(
        _outcome: dict[str, Any],
        _market: dict[str, Any],
    ) -> float | None:
        return line

    return _rows_from_outcomes(
        market,
        line_for_outcome=line_for_outcome,
        competitors=competitors,
    )

def extract_team_markets(
    markets: list[dict[str, Any]],
    *,
    competitors: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    output: dict[str, Any] = {}

    moneyline_candidates = [
        market
        for market in markets
        if (
            isinstance(market, dict)
            and market.get("type") == "MONEY"
            and _both_sides_available(market)
        )
    ]

    if moneyline_candidates:
        moneyline = min(
            moneyline_candidates,
            key=_evenness_score,
        )

        rows = _moneyline_rows(
            moneyline,
            competitors=competitors,
        )

        if rows:
            output["moneyline"] = rows

    spread = pick_main_spread(markets)

    if spread:
        rows = _spread_rows(
            spread,
            competitors=competitors,
        )

        if rows:
            output["spread"] = rows

    total = pick_main_total(markets)

    if total:
        rows = _total_rows(
            total,
            competitors=competitors,
        )

        if rows:
            output["total"] = rows

    return output

def _max_events_cap() -> int | None:
    raw = os.environ.get(
        "NOVIG_MAX_EVENTS",
        "",
    ).strip()

    if raw.isdigit():
        return int(raw)

    return None

def _env_enabled(name: str) -> bool:
    return os.environ.get(
        name,
        "",
    ).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }

def _graphql_post(
    session: requests.Session,
    query: str,
    variables: dict[str, Any] | None = None,
    *,
    retries: int = 3,
    operation_name: str | None = None,
) -> Any:
    payload: dict[str, Any] = {
        "query": query,
    }
    if operation_name:
        payload["operationName"] = operation_name

    if variables is not None:
        payload["variables"] = variables

    last_error: Exception | None = None

    for attempt in range(retries):
        try:
            response = session.post(
                GRAPHQL_URL,
                json=payload,
                headers=DEFAULT_HEADERS,
                timeout=60,
            )

            if (
                response.status_code
                in (429, 500, 502, 503, 504)
                and attempt + 1 < retries
            ):
                time.sleep(
                    0.5 * (attempt + 1)
                )
                continue

            response.raise_for_status()
            return response.json()

        except (
            requests.RequestException,
            ValueError,
        ) as exc:
            last_error = exc

            if attempt + 1 >= retries:
                break

            time.sleep(
                0.5 * (attempt + 1)
            )

    assert last_error is not None
    raise last_error

def graphql(
    session: requests.Session,
    query: str,
    variables: dict[str, Any] | None = None,
    *,
    retries: int = 3,
    operation_name: str | None = None,
) -> Any:
    body = _graphql_post(
        session,
        query,
        variables,
        retries=retries,
        operation_name=operation_name,
    )

    if body.get("errors"):
        messages = [
            str(error.get("message") or error)
            for error in body["errors"]
            if isinstance(error, dict)
        ]

        message = "; ".join(
            messages or ["unknown error"]
        )

        if body.get("data"):
            logger.warning(
                "GraphQL partial errors: %s",
                message,
            )
        else:
            raise RuntimeError(
                "GraphQL errors: " + message
            )

    return body

def _events_from_graphql_payload(
    payload: Any,
) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []

    data = payload.get("data")

    if not isinstance(data, dict):
        return []

    events = data.get("event") or []

    if not isinstance(events, list):
        return []

    return [
        event
        for event in events
        if isinstance(event, dict)
    ]

def _event_from_game_card(card: dict[str, Any]) -> dict[str, Any]:
    home = card.get("homeTeam") if isinstance(card.get("homeTeam"), dict) else {}
    away = card.get("awayTeam") if isinstance(card.get("awayTeam"), dict) else {}
    scoreboard = (
        card.get("scoreboard") if isinstance(card.get("scoreboard"), dict) else {}
    )
    is_live = bool(card.get("isLive"))
    status = str(
        scoreboard.get("status")
        or ("OPEN_INGAME" if is_live else "OPEN_PREGAME")
    )
    title = str(scoreboard.get("title") or "").strip()
    if not title:
        away_name = str(away.get("name") or "").strip()
        home_name = str(home.get("name") or "").strip()
        if away_name and home_name:
            title = f"{away_name} @ {home_name}"
    return {
        "id": card.get("eventId"),
        "description": title,
        "status": status,
        "game": {
            "scheduled_start": card.get("scheduledStart"),
            "league": card.get("league") or "NFL",
            "homeTeam": {"id": home.get("id"), "name": home.get("name")},
            "awayTeam": {"id": away.get("id"), "name": away.get("name")},
        },
    }


def events_from_trading_page(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    events: list[dict[str, Any]] = []
    for section in payload.get("sections") or []:
        if not isinstance(section, dict):
            continue
        content = section.get("content")
        if not isinstance(content, dict):
            continue
        for card in content.get("components") or []:
            if isinstance(card, dict) and card.get("type") == "game_event_card":
                events.append(_event_from_game_card(card))
    return events


def fetch_nfl_events(
    session: requests.Session,
) -> list[dict[str, Any]]:
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            response = session.get(
                TRADING_PAGE_URL,
                headers=DEFAULT_HEADERS,
                timeout=60,
            )
            if response.status_code in (429, 500, 502, 503, 504) and attempt + 1 < 3:
                time.sleep(0.5 * (attempt + 1))
                continue
            response.raise_for_status()
            events = events_from_trading_page(response.json())
            cap = _max_events_cap()
            if cap is not None:
                events = events[:cap]
            return events
        except (requests.RequestException, ValueError) as exc:
            last_err = exc
            if attempt + 1 >= 3:
                break
            time.sleep(0.5 * (attempt + 1))
    assert last_err is not None
    raise last_err


def fetch_event_markets(
    session: requests.Session,
    event_id: str,
) -> list[dict[str, Any]]:
    payload = graphql(
        session,
        _EVENT_MARKETS_QUERY,
        {
            "eventId": event_id,
            "marketVisibleWhere": _MARKET_VISIBLE_WHERE,
        },
        operation_name=EVENT_MARKETS_OPERATION,
    )

    events = _events_from_graphql_payload(
        payload
    )

    if not events:
        return []

    markets = events[0].get("markets") or []

    if not isinstance(markets, list):
        return []

    return [
        market
        for market in markets
        if isinstance(market, dict)
    ]

def build_game_snapshots(
    events: list[dict[str, Any]],
    markets_by_event_id: dict[
        str,
        list[dict[str, Any]],
    ],
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    props_games: list[dict[str, Any]] = []
    team_games: list[dict[str, Any]] = []

    for event in events:
        base = normalize_event(event)
        event_id = base.get("event_id")

        if event_id is None:
            continue

        markets = markets_by_event_id.get(
            str(event_id),
            [],
        )

        props_games.append(
            {
                **base,
                "props": extract_props(markets),
            }
        )

        team_games.append(
            {
                **base,
                "team_markets": extract_team_markets(
                    markets,
                    competitors=base.get(
                        "competitors"
                    ),
                ),
            }
        )

    return props_games, team_games

def _payload_base(
    *,
    fetched_at: str,
) -> dict[str, Any]:
    return {
        "source": "novig",
        "fetched_at": fetched_at,
        "league": "nfl",
    }

def write_snapshots(
    props_games: list[dict[str, Any]],
    team_games: list[dict[str, Any]],
    *,
    props_path: str,
) -> tuple[str, str]:
    fetched_at = datetime.now(
        _OUTPUT_TZ
    ).isoformat(timespec="seconds")

    base = _payload_base(
        fetched_at=fetched_at
    )

    props_payload = {
        **base,
        "snapshot_kind": "props",
        "games": props_games,
    }

    team_payload = {
        **base,
        "snapshot_kind": "team",
        "games": team_games,
    }

    team_path = team_output_path(
        props_path
    )
    written: list[str] = []

    for path, payload in (
        (props_path, props_payload),
        (team_path, team_payload),
    ):
        os.makedirs(
            os.path.dirname(
                os.path.abspath(path)
            ),
            exist_ok=True,
        )

        from src.scrapers.snapshot_io import write_snapshot

        written.append(str(write_snapshot(path, payload)))

    return written[0], written[1]

def _count_usable_quotes(
    props_games: list[dict[str, Any]],
    team_games: list[dict[str, Any]],
) -> tuple[int, int]:
    prop_count = sum(
        len(game.get("props") or [])
        for game in props_games
    )

    team_count = sum(
        len(game.get("team_markets") or {})
        for game in team_games
    )

    return prop_count, team_count

def selenium_fallback_enabled() -> bool:
    return _env_enabled(
        "NOVIG_ALLOW_SELENIUM"
    )

def fetch_via_selenium() -> tuple[
    list[dict[str, Any]],
    dict[str, list[dict[str, Any]]],
]:
    raise RuntimeError(
        "Novig Selenium fallback is not implemented; "
        "GraphQL at api.novig.us/v1/graphql should "
        "work without authentication. Set "
        "NOVIG_ALLOW_SELENIUM only after implementing "
        "CDP capture."
    )

def pregame_events(
    events: list[dict[str, Any]],
    *,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Drop games that are live, finished, or already past start."""
    kept: list[dict[str, Any]] = []
    dropped = 0
    for event in events:
        game = event.get("game") if isinstance(event, dict) else None
        start = game.get("scheduled_start") if isinstance(game, dict) else None
        status = event.get("status") if isinstance(event, dict) else None
        if isinstance(event, dict) and game_has_started(start, status=status, now=now):
            dropped += 1
            continue
        if isinstance(event, dict):
            kept.append(event)
    if dropped:
        logger.info("Skipping %s Novig game(s) that already started", dropped)
    return kept


def _fetch_graphql_snapshots(
    session: requests.Session,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    events = pregame_events(fetch_nfl_events(session))

    markets_by_event_id: dict[
        str,
        list[dict[str, Any]],
    ] = {}

    for event in events:
        event_id = event.get("id")

        if event_id is None:
            continue

        markets_by_event_id[
            str(event_id)
        ] = fetch_event_markets(
            session,
            str(event_id),
        )

    props_games, team_games = (
        build_game_snapshots(
            events,
            markets_by_event_id,
        )
    )

    return (
        events,
        props_games,
        team_games,
    )

def load_postgres_snapshots(
    props_games: list[dict[str, Any]],
    team_games: list[dict[str, Any]],
    *,
    scraped_at: datetime | None = None,
    props_path: str | None = None,
    team_path: str | None = None,
) -> None:
    """Upsert games to NFL Novig tables."""

    if _env_enabled("NOVIG_SKIP_DB"):
        logger.info(
            "Skipping Postgres load because "
            "NOVIG_SKIP_DB is set"
        )
        return

    try:
        from src.odds.load_snapshots import (
            load_novig_props_snapshot,
            load_novig_team_snapshot,
        )

        when = (
            scraped_at
            or datetime.now(timezone.utc)
        )

        prop_count = (
            load_novig_props_snapshot(
                props_games,
                league="nfl",
                scraped_at=when,
            )
        )

        team_count = (
            load_novig_team_snapshot(
                team_games,
                league="nfl",
                scraped_at=when,
            )
        )

        logger.info(
            "Postgres Novig NFL upserted "
            "props=%s team=%s%s%s",
            prop_count,
            team_count,
            (
                f" props_path={props_path}"
                if props_path
                else ""
            ),
            (
                f" team_path={team_path}"
                if team_path
                else ""
            ),
        )

    except Exception as exc:
        logger.error(
            "Postgres Novig NFL load failed "
            "(JSON kept): %s",
            exc,
        )

def run() -> None:
    logging.basicConfig(
        level=getattr(
            logging,
            os.environ.get(
                "LOG_LEVEL",
                "INFO",
            ).upper(),
            logging.INFO,
        ),
        format=(
            "[%(levelname)-8s] "
            "%(name)s: %(message)s"
        ),
    )

    session = requests.Session()

    events: list[dict[str, Any]] = []
    props_games: list[dict[str, Any]] = []
    team_games: list[dict[str, Any]] = []
    graphql_failed = False

    try:
        (
            events,
            props_games,
            team_games,
        ) = _fetch_graphql_snapshots(
            session
        )
    except Exception as exc:
        graphql_failed = True
        logger.error(
            "GraphQL fetch failed: %s",
            exc,
        )

    prop_count, team_count = (
        _count_usable_quotes(
            props_games,
            team_games,
        )
    )

    needs_fallback = (
        graphql_failed
        or (
            bool(events)
            and prop_count == 0
            and team_count == 0
        )
    )

    if needs_fallback:
        if selenium_fallback_enabled():
            logger.warning(
                "Attempting Selenium fallback "
                "for Novig NFL..."
            )

            try:
                (
                    events,
                    markets_by_event_id,
                ) = fetch_via_selenium()

                (
                    props_games,
                    team_games,
                ) = build_game_snapshots(
                    events,
                    markets_by_event_id,
                )

                (
                    prop_count,
                    team_count,
                ) = _count_usable_quotes(
                    props_games,
                    team_games,
                )

            except Exception as exc:
                logger.error(
                    "Selenium fallback failed: %s",
                    exc,
                )
                sys.exit(1)

            if (
                prop_count == 0
                and team_count == 0
            ):
                logger.error(
                    "Selenium fallback returned "
                    "no usable NFL quotes"
                )
                sys.exit(1)

        else:
            if graphql_failed:
                logger.error(
                    "Novig NFL GraphQL fetch failed "
                    "and NOVIG_ALLOW_SELENIUM is "
                    "not set"
                )
            else:
                logger.error(
                    "Novig NFL GraphQL returned %s "
                    "events but zero usable quotes; "
                    "set NOVIG_ALLOW_SELENIUM to "
                    "attempt browser fallback",
                    len(events),
                )

            sys.exit(1)

    props_path = resolve_props_output_path()

    props_path, team_path = write_snapshots(
        props_games,
        team_games,
        props_path=props_path,
    )

    logger.info(
        "Wrote Novig NFL snapshots: "
        "props_games=%s team_games=%s "
        "props_quotes=%s team_markets=%s "
        "props=%s team=%s",
        len(props_games),
        len(team_games),
        prop_count,
        team_count,
        props_path,
        team_path,
    )

    from src.scrapers.stage_report import StageReport

    report = StageReport(book="novig", league="nfl")
    report.mark_json(ok=True, rows=prop_count + team_count)
    load_postgres_snapshots(
        props_games,
        team_games,
        props_path=props_path,
        team_path=team_path,
    )
    report.mark_db(ok=True)
    report.log_and_exit_code()

if __name__ == "__main__":
    run()