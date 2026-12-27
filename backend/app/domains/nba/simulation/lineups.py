"""Saved RotoWire lineups and the signature that decides a rerun."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.domains.betting.player_match_keys import lookup_keys

logger = logging.getLogger(__name__)
ET = ZoneInfo("America/New_York")

_saved: dict[str, dict[str, Any]] = {}


def calendar_et_date(*, now: datetime | None = None) -> str:
    current = now.astimezone(ET) if now is not None else datetime.now(ET)
    return current.date().isoformat()


def previous_et_date(day: str) -> str:
    return (datetime.fromisoformat(day).date() - timedelta(days=1)).isoformat()


def slate_day_is_active(slate_date: str | None, *, today: str | None = None) -> bool:
    """Today's slate, or yesterday's until RotoWire posts the new day."""
    if not slate_date:
        return False
    day = today or calendar_et_date()
    if slate_date == day:
        return True
    return today is None and slate_date == previous_et_date(day)


def lineup_is_usable(lineup: dict[str, Any] | None, *, today: str | None = None) -> bool:
    if not lineup:
        return False
    if not slate_day_is_active(lineup.get("slate_date"), today=today):
        return False
    for side in ("away", "home"):
        starters = (lineup.get(side) or {}).get("starters") or []
        if len(starters) != 5:
            return False
    return True


def save_usable_lineup(event_id: str, lineup: dict[str, Any]) -> None:
    _saved[event_id] = {
        "slate_date": lineup.get("slate_date"),
        "lineup": lineup,
    }


def saved_lineup(event_id: str, *, today: str | None = None) -> dict[str, Any] | None:
    packed = _saved.get(event_id)
    if packed is None:
        return None
    if not slate_day_is_active(packed.get("slate_date"), today=today):
        return None
    return packed.get("lineup")


def clear_saved_lineups() -> None:
    _saved.clear()


def match_roster_key(name: str, roster_keys: set[str], used: set[str]) -> str | None:
    for key in lookup_keys(name):
        if key in roster_keys and key not in used:
            return key
        matches = [
            roster_key
            for roster_key in roster_keys
            if roster_key not in used and key in lookup_keys(roster_key)
        ]
        if len(matches) == 1:
            return matches[0]
    return None


def match_names(
    names: list[str], roster_keys: set[str], *, kind: str, event_id: str
) -> list[str]:
    found: list[str] = []
    used: set[str] = set()
    for name in names:
        key = match_roster_key(name, roster_keys, used)
        if key is None:
            logger.warning(
                "RotoWire %s %s did not match the roster for %s",
                kind,
                name,
                event_id,
            )
            continue
        used.add(key)
        found.append(key)
    return found


def matched_side(
    side: dict[str, Any], roster_keys: set[str], *, event_id: str
) -> dict[str, list[str]]:
    starters = [
        str(row.get("name") or "")
        for row in (side.get("starters") or [])
        if row.get("name")
    ]
    outs = [str(name) for name in (side.get("out") or [])]
    questionable = [str(name) for name in (side.get("questionable") or [])]
    return {
        "starters": match_names(starters, roster_keys, kind="starter", event_id=event_id),
        "out": match_names(outs, roster_keys, kind="out", event_id=event_id),
        "questionable": match_names(
            questionable, roster_keys, kind="questionable", event_id=event_id
        ),
    }


def signature_from_lineup(
    lineup: dict[str, Any] | None, payload: dict[str, Any] | None, event_id: str
) -> dict[str, Any] | None:
    if not lineup or not payload:
        return None
    matched = {}
    for side in ("away", "home"):
        players = ((payload.get(side) or {}).get("players")) or payload.get(f"_{side}_rows") or []
        keys = {row["key"] for row in players if row.get("key")}
        matched[side] = matched_side(lineup.get(side) or {}, keys, event_id=event_id)
    return lineup_signature(matched)


def lineup_signature(matched: dict[str, dict[str, list[str]]]) -> dict[str, Any]:
    # Questionable is omitted because the engine does not use that tag yet.
    # If it later gives those players a chance of sitting out, add it here.
    packed = {}
    for side in ("away", "home"):
        row = matched.get(side) or {}
        packed[side] = {
            "starters": sorted(row.get("starters") or []),
            "out": sorted(row.get("out") or []),
        }
    return packed
