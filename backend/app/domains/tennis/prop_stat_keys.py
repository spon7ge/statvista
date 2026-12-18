"""Canonical tennis player-prop stats shared by PrizePicks names and sportsbook keys."""

from __future__ import annotations

import re

_CANONICAL = frozenset(
    {
        "aces",
        "double_faults",
        "games_won",
        "break_points",
        "tie_breaks",
        "sets_won",
        "games_played",
    }
)

# Normalized scraper labels that are not already the canonical key.
_ALIASES: dict[str, str] = {
    "double_fault": "double_faults",
    "total_double_faults": "double_faults",
    "player_total_double_faults": "double_faults",
    "player_double_faults": "double_faults",
    "player_total_aces": "aces",
    "player_aces": "aces",
    "total_aces": "aces",
    "player_total_games_won": "games_won",
    "player_games_won": "games_won",
    "total_games": "games_played",
    "total_games_won": "games_won",
    "breakpoints": "break_points",
    "break_point": "break_points",
    "break_points_won": "break_points",
    "breakpoints_won": "break_points",
    "total_break_points": "break_points",
    "tiebreaks": "tie_breaks",
    "tie_break": "tie_breaks",
    "tiebreak": "tie_breaks",
    "total_tie_breaks": "tie_breaks",
    "tie_breakers_played": "tie_breaks",
    "total_sets_won": "sets_won",
    "total_games_played": "games_played",
}

_NON_WORD = re.compile(r"[^a-z0-9]+")
_PERIOD = re.compile(
    r"(?:^|_)(?:[1-5](?:st|nd|rd|th)_set|set_[1-5]|first_set|second_set|third_set|fourth_set|fifth_set|listed_set)(?:_|$)"
)


def _norm(stat: str) -> str:
    text = stat.strip().lower().replace("&", " and ").replace("+", " ")
    return _NON_WORD.sub("_", text).strip("_")


def canonical_tennis_stat_key(stat: str) -> str | None:
    """Map a book label onto one full-match tennis stat.

    Set-by-set markets and match lines (moneyline, fantasy score) return None.
    PrizePicks "Total Games" is the match game count, which is games played.
    """
    key = _norm(stat)
    if not key or _PERIOD.search(key):
        return None
    if key in _CANONICAL:
        return key
    return _ALIASES.get(key)
