"""Settle simulated runs against real prices. This is not a placeholder."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from app.domains.nba.simulation.engine import SimulationRuns

_CALIBRATION_PATH = Path(__file__).with_name("prop_calibration.json")


def _load_calibration() -> dict[str, tuple[float, float]]:
    if not _CALIBRATION_PATH.is_file():
        return {}
    raw = json.loads(_CALIBRATION_PATH.read_text(encoding="utf-8"))
    return {stat: (float(pair[0]), float(pair[1])) for stat, pair in raw.items()}


# Loaded once. Each value is (a, b) for sigmoid(a + b * logit(over chance)).
_PROP_CALIBRATION = _load_calibration()

_COMBO = {
    "pts_rebs": ("points", "rebounds"),
    "pts_asts": ("points", "assists"),
    "rebs_asts": ("rebounds", "assists"),
    "pts_rebs_asts": ("points", "rebounds", "assists"),
}
_GAME_KINDS = {"spread", "total", "moneyline"}
_MIN_EV = 0.005


def american_to_decimal(american: int) -> float:
    if american > 0:
        return 1 + american / 100
    return 1 + 100 / abs(american)


def expected_value(*, win: float, loss: float, decimal_odds: float) -> float:
    return win * (decimal_odds - 1) - loss


def ev_error(*, win: float, loss: float, decimal_odds: float, games: int) -> float:
    """95% margin on EV from the number of simulated games. Not model error."""
    ev = expected_value(win=win, loss=loss, decimal_odds=decimal_odds)
    variance = win * (decimal_odds - 1) ** 2 + loss - ev**2
    return 1.96 * (max(variance, 0.0) / max(games, 1)) ** 0.5


def settle_line(values: np.ndarray, *, line: float, side: str) -> tuple[float, float, float]:
    if side == "under":
        wins = values < line
        pushes = values == line
    else:
        wins = values > line
        pushes = values == line
    n = max(len(values), 1)
    win = float(np.count_nonzero(wins) / n)
    push = float(np.count_nonzero(pushes) / n)
    loss = float(1 - win - push)
    return win, push, loss


def price_bets(
    runs: SimulationRuns,
    quotes: list[dict[str, Any]],
    *,
    books_same_line: dict[tuple, list[dict[str, Any]]],
    out_keys: set[str],
    engine_stats: tuple[str, ...],
    score_targeted: bool,
    stale_books: set[str],
    home_abbrev: str,
    away_abbrev: str,
    uses_market_lines: bool = False,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for quote in quotes:
        kind = str(quote.get("kind") or "")
        book = str(quote.get("book") or "")
        american = quote.get("american")
        if book in stale_books or book == "underdog":
            continue
        if not isinstance(american, int):
            continue
        if (score_targeted or uses_market_lines) and kind in _GAME_KINDS:
            continue
        values = _values_for_quote(runs, quote, engine_stats, out_keys)
        if values is None:
            continue
        side = str(quote.get("side") or "")
        line = float(quote.get("line") or 0)
        win, push, loss = settle_line(values, line=line, side=side)
        if kind == "prop":
            win, push, loss = _calibrate_prop(
                win, push, loss, side=side, stat=str(quote.get("stat") or "")
            )
        decided = win + loss
        if decided <= 0:
            continue
        decimal = american_to_decimal(american)
        ev = expected_value(win=win, loss=loss, decimal_odds=decimal)
        if ev <= _MIN_EV:
            continue
        key = _best_key(quote)
        best = _best_price(
            books_same_line.get(key) or [],
            stale_books,
            american,
            book,
            line,
        )
        rows.append(
            {
                "kind": kind,
                "market": _market_name(quote),
                "bet": _bet_label(quote, home_abbrev, away_abbrev),
                "player_key": quote.get("player_key"),
                "player_name": quote.get("player_name"),
                "stat": quote.get("stat"),
                "side": side,
                "line": line,
                "book": book,
                "american": american,
                "ev": ev,
                "ev_error": ev_error(
                    win=win, loss=loss, decimal_odds=decimal, games=len(values)
                ),
                "simulated": win / decided,
                "implied": 1 / decimal,
                "win": win,
                "push": push,
                "loss": loss,
                "best_price": best,
            }
        )
    rows.sort(key=lambda row: row["ev"], reverse=True)
    return rows


def _calibrate_prop(
    win: float, push: float, loss: float, *, side: str, stat: str
) -> tuple[float, float, float]:
    """Map the decided over chance through the fitted curve, then refill win/loss."""
    entry = _PROP_CALIBRATION.get(stat)
    decided = win + loss
    if entry is None or decided <= 0:
        return win, push, loss
    raw_over = win / decided if side != "under" else loss / decided
    raw_over = min(max(raw_over, 1e-6), 1 - 1e-6)
    a, b = entry
    corrected = 1 / (1 + np.exp(-(a + b * np.log(raw_over / (1 - raw_over)))))
    if side == "under":
        return (1 - corrected) * decided, push, corrected * decided
    return corrected * decided, push, (1 - corrected) * decided


def _values_for_quote(runs, quote, engine_stats, out_keys) -> np.ndarray | None:
    kind = quote.get("kind")
    if kind == "prop":
        player_key = quote.get("player_key")
        if not player_key or player_key in out_keys:
            return None
        if player_key not in runs.player_keys:
            return None
        stat = str(quote.get("stat") or "")
        series = _player_stat(runs, player_key, stat, engine_stats)
        if series is None:
            return None
        if runs.player_minutes is None:
            return series
        index = runs.player_keys.index(player_key)
        played = runs.player_minutes[:, index] > 0
        if float(np.mean(played)) < 0.5:
            return None
        return series[played]
    margin = runs.team_score[:, 1].astype(np.int32) - runs.team_score[:, 0].astype(np.int32)
    total = runs.team_score.sum(axis=1)
    if kind == "spread":
        return margin if quote.get("side") == "home" else -margin
    if kind == "total":
        return total
    if kind == "moneyline":
        # Moneyline wins when the team scores more. Line 0, no push in practice
        # after we treat ties as pushes.
        return margin if quote.get("side") == "home" else -margin
    return None


def _player_stat(runs, player_key, stat, engine_stats) -> np.ndarray | None:
    index = runs.player_keys.index(player_key)
    if stat in engine_stats:
        return runs.player_stats[:, index, engine_stats.index(stat)]
    parts = _COMBO.get(stat)
    if not parts or any(part not in engine_stats for part in parts):
        return None
    total = np.zeros(runs.player_stats.shape[0], dtype=np.int32)
    for part in parts:
        total += runs.player_stats[:, index, engine_stats.index(part)]
    return total


def _best_key(quote: dict[str, Any]) -> tuple:
    if quote.get("kind") == "prop":
        return (
            quote.get("player_key"),
            quote.get("stat"),
            quote.get("side"),
            float(quote.get("line") or 0),
        )
    return (quote.get("kind"), quote.get("side"), float(quote.get("line") or 0))


def _best_price(candidates, stale_books, american, book, line) -> dict[str, Any]:
    best = {"book": book, "american": american}
    best_decimal = american_to_decimal(american)
    for row in candidates:
        other = row.get("book")
        price = row.get("american")
        other_line = row.get("line")
        if other_line is not None and float(other_line) != float(line):
            continue
        if other in stale_books or other == "underdog" or not isinstance(price, int):
            continue
        decimal = american_to_decimal(price)
        if decimal > best_decimal:
            best = {"book": other, "american": price}
            best_decimal = decimal
    return best


def _market_name(quote: dict[str, Any]) -> str:
    kind = quote.get("kind")
    if kind == "prop":
        return str(quote.get("stat") or "prop")
    return str(kind)


def _bet_label(quote: dict[str, Any], home: str, away: str) -> str:
    kind = quote.get("kind")
    side = quote.get("side")
    line = quote.get("line")
    if kind == "prop":
        name = quote.get("player_name") or quote.get("player_key")
        stat = str(quote.get("stat") or "").replace("_", " ")
        return f"{name} {side} {line} {stat}"
    if kind == "total":
        return f"{str(side).title()} {line} total"
    team = home if side == "home" else away
    if kind == "moneyline":
        return f"{team} moneyline"
    book_line = quote.get("book_line")
    shown = float(book_line) if book_line is not None else -float(line or 0)
    return f"{team} {shown:+g}"
