"""Parse Tennis My Life match CSVs into one row per player.

The files stay on disk under ``tml-data``. Completed-set rules follow a
standard set (6 games with a two-game margin, or 7-5 / 7-6). A bracketed
or double-digit set is a match tiebreak: it counts as a set and a tiebreak,
not as games. An unfinished set in a retirement counts its games only.
"""

from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_WALKOVER = frozenset({"W/O", "WO", "DEF", "ABD", "UNP", "DEFAULT"})


def parse_score(score: str) -> tuple[int, int, int, int, int] | None:
    """Winner games, loser games, winner sets, loser sets, tiebreaks."""
    winner_games = loser_games = winner_sets = loser_sets = tiebreaks = 0
    saw = False
    for token in (score or "").replace(",", " ").split():
        cleaned = token.strip().upper().rstrip(".")
        if cleaned in _WALKOVER or cleaned == "RET":
            continue
        pair = token.strip().strip("[]")
        left, sep, right = pair.partition("-")
        if not sep:
            continue
        left_n = _leading_int(left)
        right_n = _leading_int(right)
        if left_n is None or right_n is None or left_n == right_n:
            continue
        saw = True
        match_tiebreak = token.strip().startswith("[") or left_n >= 10 or right_n >= 10
        if _set_complete(left_n, right_n, match_tiebreak):
            if left_n > right_n:
                winner_sets += 1
            else:
                loser_sets += 1
        if match_tiebreak:
            tiebreaks += 1
            continue
        winner_games += left_n
        loser_games += right_n
        if {left_n, right_n} == {6, 7}:
            tiebreaks += 1
    if not saw:
        return None
    return winner_games, loser_games, winner_sets, loser_sets, tiebreaks


def games_from_row(row: dict[str, Any]) -> list[dict[str, Any]]:
    """One played match as a winner row and a loser row."""
    winner = str(row.get("winner_name") or "").strip()
    loser = str(row.get("loser_name") or "").strip()
    if not winner or not loser:
        return []
    date = str(row.get("tourney_date") or "").strip()
    season = int(date[:4]) if len(date) >= 4 and date[:4].isdigit() else 0
    match_num = _optional_int(row.get("match_num")) or 0
    parsed = parse_score(str(row.get("score") or ""))
    winner_stats, loser_stats = _stats(row, parsed)
    winner_stats["won"] = 1
    loser_stats["won"] = 0
    if parsed is not None:
        winner_games, loser_games, *_rest = parsed
        winner_stats["opponent_games"] = loser_games
        loser_stats["opponent_games"] = winner_games
    shared = {
        "date": _iso_date(date),
        "match_num": match_num,
        "season": season,
        "played": True,
    }
    return [
        {**shared, "player": winner, "opponent": loser, "stats": winner_stats},
        {**shared, "player": loser, "opponent": winner, "stats": loser_stats},
    ]


def load_match_games(directory: Path) -> list[dict[str, Any]]:
    """Every player-match in ``directory``. A bad file is logged and skipped."""
    if not directory.is_dir():
        return []
    games: list[dict[str, Any]] = []
    for path in sorted(directory.rglob("*.csv")):
        try:
            games.extend(_games_in_file(path))
        except OSError as exc:
            logger.warning("tennis match file %s skipped: %s", path.name, exc)
    return games


def _games_in_file(path: Path) -> list[dict[str, Any]]:
    games: list[dict[str, Any]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or "winner_name" not in reader.fieldnames:
            return []
        for row in reader:
            games.extend(games_from_row(row))
    return games


def _stats(
    row: dict[str, Any],
    parsed: tuple[int, int, int, int, int] | None,
) -> tuple[dict[str, int], dict[str, int]]:
    winner: dict[str, int] = {}
    loser: dict[str, int] = {}
    _put(winner, "aces", row.get("w_ace"))
    _put(loser, "aces", row.get("l_ace"))
    _put(winner, "double_faults", row.get("w_df"))
    _put(loser, "double_faults", row.get("l_df"))
    winner_breaks = _breaks(row.get("l_bpFaced"), row.get("l_bpSaved"))
    loser_breaks = _breaks(row.get("w_bpFaced"), row.get("w_bpSaved"))
    if winner_breaks is not None:
        winner["break_points"] = winner_breaks
    if loser_breaks is not None:
        loser["break_points"] = loser_breaks
    if parsed is not None:
        winner_games, loser_games, winner_sets, loser_sets, tiebreaks = parsed
        winner["games_won"] = winner_games
        loser["games_won"] = loser_games
        winner["games_played"] = loser["games_played"] = winner_games + loser_games
        winner["sets_won"] = winner_sets
        loser["sets_won"] = loser_sets
        winner["tie_breaks"] = loser["tie_breaks"] = tiebreaks
    return winner, loser


def _put(stats: dict[str, int], key: str, raw: Any) -> None:
    value = _optional_int(raw)
    if value is not None:
        stats[key] = value


def _breaks(faced: Any, saved: Any) -> int | None:
    faced_n = _optional_int(faced)
    saved_n = _optional_int(saved)
    if faced_n is None or saved_n is None or saved_n > faced_n:
        return None
    return faced_n - saved_n


def _set_complete(left: int, right: int, match_tiebreak: bool) -> bool:
    if match_tiebreak:
        return True
    high, low = max(left, right), min(left, right)
    if high == 7 and low in {5, 6}:
        return True
    return high == 6 and low <= 4


def _leading_int(text: str) -> int | None:
    digits = []
    for char in text:
        if char.isdigit():
            digits.append(char)
        else:
            break
    if not digits:
        return None
    return int("".join(digits))


def _optional_int(raw: Any) -> int | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        return int(float(text))
    except ValueError:
        return None


def _iso_date(raw: str) -> str:
    if len(raw) == 8 and raw.isdigit():
        return f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}"
    return raw
