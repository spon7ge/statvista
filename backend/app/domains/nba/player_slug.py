"""NBA player URL slugs.

A slug is built from a name, never the other way around. Hyphens stay in
names such as Gilgeous-Alexander, so turning a slug back into a name would
split those players.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from app.domains.betting.player_match_keys import lookup_keys, match_player_key
from app.domains.betting.season_log_cache import read_cached_logs
from app.providers.espn.nba_roster import get_nba_player_index

_APOSTROPHES = str.maketrans("", "", "'’.")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def player_slug(name: str) -> str:
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.casefold().translate(_APOSTROPHES)
    text = _NON_ALNUM.sub("-", text).strip("-")
    return text


def resolve_player_key(slug: str, names: Iterable[str]) -> str | None:
    """Exact slug first, then lookup_keys variants. Ambiguous variants miss."""
    wanted = player_slug(slug)
    if not wanted:
        return None
    exact: dict[str, str] = {}
    variants: dict[str, set[str]] = {}
    for name in names:
        key = match_player_key(name)
        if not key:
            continue
        exact_slug = player_slug(name)
        if exact_slug:
            previous = exact.get(exact_slug)
            if previous is None:
                exact[exact_slug] = key
            elif previous != key:
                exact[exact_slug] = ""
        for variant in lookup_keys(name)[1:]:
            variant_slug = player_slug(variant)
            if not variant_slug or variant_slug == exact_slug:
                continue
            variants.setdefault(variant_slug, set()).add(key)
    hit = exact.get(wanted)
    if hit:
        return hit
    if hit == "":
        return None
    keys = variants.get(wanted) or set()
    if len(keys) == 1:
        return next(iter(keys))
    return None


def log_player_names(rows: list) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = str(row.get("PLAYER_NAME") or "").strip()
        if name and name not in seen:
            seen.add(name)
            names.append(name)
    return names


async def nba_slug_names() -> tuple[list[str], dict, bool]:
    """Names from the logs and the ESPN index, plus whether ESPN answered."""
    logs = read_cached_logs("nba")
    names = log_player_names(logs.get("player_base") or [])
    espn_ok = True
    try:
        index = await get_nba_player_index()
    except Exception:
        index = {}
        espn_ok = False
    if not index:
        espn_ok = False
    for key in index:
        names.append(key)
    return names, index, espn_ok


async def resolve_nba_player_key(slug: str) -> tuple[str | None, dict, bool]:
    names, index, espn_ok = await nba_slug_names()
    return resolve_player_key(slug, names), index, espn_ok
