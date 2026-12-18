"""Shared prop-board player join keys (DFS ↔ Parlay / scrapers)."""

from __future__ import annotations

import re
import unicodedata

# Alternate strong-normed spellings → canonical strong-normed (prefer DFS shape).
PLAYER_NAME_ALIASES: dict[str, str] = {
    "jessica lynn shepard": "jessica shepard",
    # Underdog omits Jr.; PP / Parlay / scrapers usually include it.
    "bobby witt jr.": "bobby witt",
}

# Books keep a generation suffix that the stats log drops.
_GENERATION = re.compile(r" (?:iii|ii|iv|jr\.?|sr\.?|v)$")

# Short given name on a book, full given name in the log (or the reverse).
_GIVEN_NAME = {
    "matt": "matthew",
}

_WS = re.compile(r"\s+")


def strong_norm_player_name(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = _WS.sub(" ", s.casefold().strip())
    return s


def match_player_key(name: str) -> str:
    key = strong_norm_player_name(name)
    if not key:
        return ""
    key = PLAYER_NAME_ALIASES.get(key, key)
    key = _GENERATION.sub("", key).strip()
    return _canonical_given_name(key)


def _canonical_given_name(key: str) -> str:
    first, sep, rest = key.partition(" ")
    mapped = _GIVEN_NAME.get(first)
    if mapped is None or not sep:
        return key
    return f"{mapped} {rest}"
