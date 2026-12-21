"""Canonical tennis board markets: moneyline, games spread, total games, games won."""

from __future__ import annotations

import re

_PROP_CANONICAL = frozenset({"games_won", "total_games"})
_PROP_ALIASES = {
    "player_total_games_won": "games_won",
    "player_games_won": "games_won",
    "total_games_won": "games_won",
    "games_played": "total_games",
    "total_games_played": "total_games",
}
_GAME_MARKETS = {
    "moneyline": "moneyline",
    "spread": "games_spread",
    "games_spread": "games_spread",
    "total": "total_games",
    "total_games": "total_games",
}
_NON_WORD = re.compile(r"[^a-z0-9]+")
_PERIOD = re.compile(
    r"(?:^|_)(?:[1-5](?:st|nd|rd|th)_set|set_[1-5]|first_set|second_set|third_set|fourth_set|fifth_set|listed_set)(?:_|$)"
)


def _norm(stat: str) -> str:
    text = stat.strip().lower().replace("&", " and ").replace("+", " ")
    return _NON_WORD.sub("_", text).strip("_")


def canonical_tennis_stat_key(stat: str) -> str | None:
    key = _norm(stat)
    if not key or _PERIOD.search(key):
        return None
    if key in _PROP_CANONICAL:
        return key
    return _PROP_ALIASES.get(key)


def canonical_tennis_game_market(market: str) -> str | None:
    return _GAME_MARKETS.get(_norm(market))
