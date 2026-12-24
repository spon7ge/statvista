"""NFL player URL slugs.

Reuse the NBA slug and lookup helpers. A slug is built from a name, never the
other way around.
"""

from __future__ import annotations

import logging

from app.domains.betting.nfl_log_cache import load_nfl_table
from app.domains.betting.player_match_keys import match_player_key
from app.domains.nba.player_slug import player_slug, resolve_player_key
from app.providers.espn.nfl_roster import get_nfl_player_index, norm_player_name

logger = logging.getLogger(__name__)

__all__ = [
    "nfl_slug_is_collision",
    "nfl_slug_names",
    "player_slug",
    "resolve_nfl_player_key",
]

_NAME_TABLES = ("player_week", "player_reg", "rosters")
_NAME_FIELDS = ("player_display_name", "full_name", "player_name")


def _names_from_table(table: str) -> list[str]:
    try:
        frame = load_nfl_table(table)
    except Exception as exc:
        # Missing cache is expected; lookup can still use ESPN names.
        logger.warning("nfl %s cache unavailable: %s", table, exc)
        return []
    columns = set(getattr(frame, "columns", []) or [])
    field = next((name for name in _NAME_FIELDS if name in columns), None)
    if field is None:
        return []
    names: list[str] = []
    for row in frame.iter_rows(named=True):
        name = str(row.get(field) or "").strip()
        if name:
            names.append(name)
    return names


async def nfl_slug_names() -> tuple[list[str], dict, bool]:
    names: list[str] = []
    for table in _NAME_TABLES:
        names.extend(_names_from_table(table))
    espn_ok = True
    try:
        index = await get_nfl_player_index()
    except Exception as exc:
        logger.warning("ESPN NFL player index unavailable: %s", exc)
        index = {}
        espn_ok = False
    if not index:
        espn_ok = False
    for entry in index.values():
        names.append(str(entry.get("name") or ""))
    return names, index, espn_ok


def _row_name(row: dict) -> str:
    for field in _NAME_FIELDS:
        name = str(row.get(field) or "").strip()
        if name:
            return name
    return ""


def _row_gsis(row: dict) -> str:
    return str(row.get("player_id") or row.get("gsis_id") or "").strip()


def _row_espn(row: dict) -> str:
    return str(row.get("espn_id") or "").strip()


def _cache_identity_rows() -> list[dict]:
    rows: list[dict] = []
    for table in _NAME_TABLES:
        try:
            frame = load_nfl_table(table)
        except Exception as exc:
            logger.warning("nfl %s cache unavailable: %s", table, exc)
            continue
        for row in frame.iter_rows(named=True):
            rows.append(dict(row))
    return rows


def nfl_key_has_colliding_ids(key: str, slug: str, index: dict) -> bool:
    """True when two ESPN or gsis identities share this resolved name key."""
    wanted = player_slug(slug)
    espn_ids: set[str] = set()
    gsis_ids: set[str] = set()
    for row in _cache_identity_rows():
        name = _row_name(row)
        if not name:
            continue
        if match_player_key(name) != key and player_slug(name) != wanted:
            continue
        gsis = _row_gsis(row)
        espn = _row_espn(row)
        if gsis:
            gsis_ids.add(gsis)
        if espn:
            espn_ids.add(espn)
    for entry in index.values():
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "")
        if (
            match_player_key(name) != key
            and player_slug(name) != wanted
            and norm_player_name(name) != norm_player_name(key)
        ):
            continue
        espn = str(entry.get("espn_id") or "").strip()
        if espn:
            espn_ids.add(espn)
    return len(espn_ids) > 1 or len(gsis_ids) > 1


async def nfl_slug_is_collision(slug: str) -> bool:
    names, index, _espn_ok = await nfl_slug_names()
    key = resolve_player_key(slug, names)
    return bool(key) and nfl_key_has_colliding_ids(key, slug, index)


async def resolve_nfl_player_key(slug: str) -> tuple[str | None, dict, bool]:
    names, index, espn_ok = await nfl_slug_names()
    key = resolve_player_key(slug, names)
    if not key:
        return None, index, espn_ok
    # NBA resolve_player_key treats identical display names as one key. NFL
    # identity is the ESPN/gsis id, so two ids on that slug are a miss.
    if nfl_key_has_colliding_ids(key, slug, index):
        return None, index, espn_ok
    return key, index, espn_ok
