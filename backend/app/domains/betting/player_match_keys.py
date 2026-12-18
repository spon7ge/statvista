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
    return PLAYER_NAME_ALIASES.get(key, key)


def lookup_keys(name: str) -> tuple[str, ...]:
    """Exact key, then the same name without a generation suffix or short given name.

    The exact key stays first so Michael Carter II does not take Michael Carter's
    games. A book that writes ``Aaron Jones Sr.`` still finds ``Aaron Jones``.
    """
    key = match_player_key(name)
    if not key:
        return ()
    ordered: list[str] = [key]
    bare = _GENERATION.sub("", key).strip()
    if bare and bare not in ordered:
        ordered.append(bare)
    for item in tuple(ordered):
        for variant in (_canonical_given_name(item), _short_given_name(item)):
            if variant and variant not in ordered:
                ordered.append(variant)
    return tuple(ordered)


def _canonical_given_name(key: str) -> str:
    first, sep, rest = key.partition(" ")
    mapped = _GIVEN_NAME.get(first)
    if mapped is None or not sep:
        return key
    return f"{mapped} {rest}"


def _short_given_name(key: str) -> str:
    first, sep, rest = key.partition(" ")
    if not sep:
        return key
    for short, full in _GIVEN_NAME.items():
        if first == full:
            return f"{short} {rest}"
    return key
