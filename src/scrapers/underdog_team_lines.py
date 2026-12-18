"""Full-game team lines from Underdog's prediction-markets board.

The pick'em feed (``product`` omitted) is player props only. Moneylines,
spreads, and totals are on ``product=prediction_markets``. Period boards and
futures use other categories and stay out, matching the other books' full-game
team files.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

import requests

from src.scrapers.game_clock import game_has_started

logger = logging.getLogger(__name__)

_PREDICTION_PRODUCT = "prediction_markets"
_OPEN_STATUSES = frozenset({"", "active", "enabled", "open"})
_CORE_MARKETS = {
    "moneyline": "moneyline",
    "spread": "spread",
    "points": "total",
}
_TOTAL_CHOICES = {"higher": "over", "lower": "under", "over": "over", "under": "under"}
_SIGNED_NUMBER = re.compile(r"[+-]\d+(?:\.\d+)?")
_AMERICAN = re.compile(r"[+-]?\d+")
_MINUS = str.maketrans({"−": "-", "–": "-", "—": "-"})


@dataclass
class TeamLine:
    """One side of a full-game moneyline, spread, or total."""

    market: str
    side: str
    line: float | None
    american: int
    event_name: str
    start_time: str | None
    sport_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Flat game_lines row the other books already write."""
        return {
            "market": self.market,
            "event_name": self.event_name,
            "start_time": self.start_time,
            "side": self.side,
            "line": self.line,
            "american": self.american,
        }


def team_lines_params(sport_id: str | None) -> dict[str, str]:
    """Query string for one sport's prediction-markets board."""
    params = {"product": _PREDICTION_PRODUCT}
    if sport_id:
        params["sport_id"] = sport_id
    return params


def fetch_team_lines_payload(
    url: str,
    headers: dict[str, str],
    sport_allowlist: frozenset[str] | None,
) -> dict[str, Any]:
    """Fetch prediction-market lines for the allowlist, or every sport when unset."""
    sports: list[str | None] = sorted(sport_allowlist) if sport_allowlist else [None]
    merged: dict[str, list[Any]] = {
        "appearances": [],
        "games": [],
        "over_under_lines": [],
        "players": [],
        "solo_games": [],
    }
    seen = {key: set() for key in merged}
    for sport in sports:
        payload = _fetch_json(url, headers, team_lines_params(sport))
        for key, rows in merged.items():
            for item in payload.get(key) or []:
                if not isinstance(item, dict):
                    continue
                ident = item.get("id")
                if ident is not None:
                    if ident in seen[key]:
                        continue
                    seen[key].add(ident)
                rows.append(item)
    logger.info(
        "Prediction-market payload: games=%s lines=%s",
        len(merged["games"]),
        len(merged["over_under_lines"]),
    )
    return merged


def extract_team_lines(
    payload: dict[str, Any],
    sport_allowlist: frozenset[str] | None,
    *,
    markets: dict[str, str] | None = None,
) -> list[TeamLine]:
    """Full-game moneyline, spread, and total. One main number per game."""
    games = _games_by_id(payload.get("games") or [])
    market_map = _CORE_MARKETS if markets is None else markets
    chosen: dict[tuple[Any, ...], tuple[float, list[TeamLine]]] = {}
    for raw in payload.get("over_under_lines") or []:
        if not isinstance(raw, dict):
            continue
        built = _board(raw, games, sport_allowlist, market_map)
        if built is None:
            continue
        key, score, rows = built
        current = chosen.get(key)
        if current is None or score < current[0]:
            chosen[key] = (score, rows)

    out: list[TeamLine] = []
    for _score, rows in chosen.values():
        out.extend(rows)
    logger.info("Extracted %s full-game team line(s)", len(out))
    return out


def group_team_lines_by_sport(lines: list[TeamLine]) -> dict[str, list[TeamLine]]:
    """Group team lines by sport_id (empty → unknown)."""
    grouped: dict[str, list[TeamLine]] = {}
    for line in lines:
        grouped.setdefault(line.sport_id or "unknown", []).append(line)
    return grouped


def _fetch_json(url: str, headers: dict[str, str], params: dict[str, str]) -> dict[str, Any]:
    logger.info("Fetching team lines from %s params=%s", url, params)
    try:
        response = requests.get(url, headers=headers, params=params, timeout=60)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        logger.error("Team-line request failed: %s", exc)
        raise
    except ValueError as exc:
        logger.error("Team-line response was not JSON: %s", exc)
        raise
    if not isinstance(data, dict):
        raise ValueError("Team-line response was not an object")
    return data


def _games_by_id(games: list[Any]) -> dict[Any, dict[str, Any]]:
    out: dict[Any, dict[str, Any]] = {}
    for game in games:
        if isinstance(game, dict) and game.get("id") is not None:
            out[game["id"]] = game
            out[str(game["id"])] = game
    return out


def _board(
    raw: dict[str, Any],
    games: dict[Any, dict[str, Any]],
    sport_allowlist: frozenset[str] | None,
    markets: dict[str, str] | None = None,
) -> tuple[tuple[Any, ...], float, list[TeamLine]] | None:
    over_under = raw.get("over_under") or {}
    if not isinstance(over_under, dict) or over_under.get("category") != "core":
        return None
    appearance_stat = over_under.get("appearance_stat") or {}
    if not isinstance(appearance_stat, dict):
        return None
    market_map = _CORE_MARKETS if markets is None else markets
    market = market_map.get(str(appearance_stat.get("stat") or ""))
    if market is None:
        return None
    # Full-game totals share stat "points". Football and basketball say
    # "Total Points"; hockey says "Total Goals". Period totals are not "core".

    match_id = appearance_stat.get("match_id")
    game = games.get(match_id)
    if game is None:
        game = games.get(str(match_id))
    if game is None:
        return None
    sport_id = str(game.get("sport_id") or "").strip().upper()
    if sport_allowlist is not None and sport_id not in sport_allowlist:
        return None
    start = game.get("scheduled_at") or game.get("scheduledAt") or game.get("start_time")
    if game_has_started(start, status=game.get("status")):
        return None
    event_name = str(game.get("full_team_names_title") or game.get("title") or "").strip()
    if not event_name:
        return None

    rows: list[TeamLine] = []
    americans: list[int] = []
    seen: set[str] = set()
    total_line = _abs_number(raw.get("stat_value"))
    for option in raw.get("options") or []:
        if not isinstance(option, dict):
            continue
        status = str(option.get("status") or "").strip().lower()
        if status not in _OPEN_STATUSES:
            continue
        american = _american(option.get("american_price"))
        if american is None:
            continue
        side, number = _side_and_line(market, option, total_line)
        if side is None or (market != "moneyline" and number is None):
            continue
        token = side.casefold()
        if token in seen:
            continue
        seen.add(token)
        rows.append(
            TeamLine(
                market=market,
                side=side,
                line=number,
                american=american,
                event_name=event_name,
                start_time=str(start) if start else None,
                sport_id=sport_id,
            )
        )
        americans.append(american)

    if market == "total":
        if seen != {"over", "under"}:
            return None
    elif len(rows) != 2:
        return None
    return (sport_id, match_id, market), _distance_from_even(americans), rows


def _side_and_line(
    market: str,
    option: dict[str, Any],
    total_line: float | None,
) -> tuple[str | None, float | None]:
    if market == "total":
        side = _TOTAL_CHOICES.get(str(option.get("choice") or "").strip().lower())
        return side, total_line
    side = str(option.get("selection_header") or "").strip()
    if not side:
        return None, None
    if market == "moneyline":
        return side, None
    return side, _signed_line(option)


def _signed_line(option: dict[str, Any]) -> float | None:
    for key in ("selection_subheader", "choice_display"):
        match = _SIGNED_NUMBER.search(str(option.get(key) or "").translate(_MINUS))
        if match:
            return float(match.group())
    return None


def _american(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value or None
    if isinstance(value, float):
        number = int(value)
        return number or None
    match = _AMERICAN.search(str(value).translate(_MINUS).strip())
    if match is None:
        return None
    number = int(match.group())
    return number or None


def _abs_number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return abs(float(str(value).strip()))
    except (TypeError, ValueError):
        return None


def _distance_from_even(americans: list[int]) -> float:
    """How far both prices sit from a coin flip. Lower is the main number."""
    total = 0.0
    for american in americans:
        if american > 0:
            implied = 100.0 / (american + 100.0)
        else:
            implied = abs(american) / (abs(american) + 100.0)
        total += abs(implied - 0.5)
    return total
