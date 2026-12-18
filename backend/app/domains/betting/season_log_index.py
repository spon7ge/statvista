"""Player lookup over a season-log bucket.

The prop board asks for one player at a time. Scanning every row on each ask
copies the whole season. The index keeps the original row dicts and orders
each player newest first.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.domains.betting.player_match_keys import match_player_key

# (league, bucket, fetched_at or id(rows)) -> (signature, index)
# The signature includes the list id and the first and last row. CPython can
# reuse an id after the previous list is collected, and a bare id would then
# return the old index.
_Signature = tuple[int, int, int, int]
_memo: dict[tuple[str, str, float | int], tuple[_Signature, dict[str, list[dict[str, Any]]]]] = {}


def clear_player_index_cache() -> None:
    _memo.clear()


def build_player_index(rows: list[Any]) -> dict[str, list[dict[str, Any]]]:
    """Group log rows by ``match_player_key(PLAYER_NAME)``, newest first.

    The lists hold the same dicts as ``rows``. Nothing is copied.
    """
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = match_player_key(str(row.get("PLAYER_NAME") or ""))
        if not key:
            continue
        grouped.setdefault(key, []).append(row)
    for group in grouped.values():
        group.sort(key=_date_key, reverse=True)
    return grouped


def cached_player_index(
    rows: list[Any],
    *,
    league: str,
    bucket: str,
    fetched_at: float | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Reuse an index until the log file's ``fetched_at`` or the list changes.

    Callers that do not know ``fetched_at`` yet key on the list object. A new
    timestamp builds again even when the list object is the same.
    """
    source = rows if isinstance(rows, list) else []
    stamp: float | int = id(source) if fetched_at is None else fetched_at
    cache_key = (league, bucket, stamp)
    signature = _signature(source)
    remembered = _memo.get(cache_key)
    if remembered is not None and remembered[0] == signature:
        return remembered[1]
    built = build_player_index(source)
    _memo[cache_key] = (signature, built)
    return built


def _signature(rows: list[Any]) -> _Signature:
    if not rows:
        return (id(rows), 0, 0, 0)
    return (id(rows), len(rows), id(rows[0]), id(rows[-1]))


def _date_key(row: dict[str, Any]) -> str:
    raw = row.get("GAME_DATE") or row.get("date")
    text = str(raw or "").strip()
    if len(text) >= 10 and text[4] == "-" and text[7] == "-":
        return text[:10]
    for fmt in ("%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return text
