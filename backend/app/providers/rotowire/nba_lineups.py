from __future__ import annotations

import asyncio
import logging
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

ET = ZoneInfo("America/New_York")
ROTOWIRE_TTL_SECONDS = 180

# ESPN scoreboard tricodes that differ from RotoWire ``lineup__abbr``.
_ESPN_TO_ROTOWIRE = {
    "GS": "GSW",
    "NO": "NOP",
    "NY": "NYK",
    "PHO": "PHX",
    "SA": "SAS",
    "UTAH": "UTA",
    "WSH": "WAS",
}

_ROOT = Path(__file__).resolve().parents[4]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

_cache: dict[str, object] = {
    "date_et": None,
    "expires_at": 0.0,
    "by_abbr": None,
    "slate": None,
}
_scrape_lock = threading.Lock()


def clear_rotowire_lineups_cache() -> None:
    _cache.update(
        {
            "date_et": None,
            "expires_at": 0.0,
            "by_abbr": None,
            "slate": None,
        }
    )


def _starters_by_abbr(slate: dict[str, Any]) -> dict[str, list[dict[str, str | None]]]:
    by_abbr: dict[str, list[dict[str, str | None]]] = {}
    for game in slate.get("games") or []:
        for side in ("away", "home"):
            abbr = game.get(f"{side}_abbr")
            starters = (game.get(side) or {}).get("starters") or []
            if abbr and starters:
                by_abbr[str(abbr)] = starters
    return by_abbr


def _scrape_starters_by_abbr() -> dict[str, list[dict[str, str | None]]]:
    return _starters_by_abbr(_scrape_slate())


def _scrape_slate() -> dict[str, Any]:
    from src.scrapers.nba.rotowire_starters_scraper import NBADailyLineups

    scraper = NBADailyLineups()
    parsed = scraper.getDict()
    games: list[dict[str, Any]] = []
    for matchup_el, row in zip(scraper._matchup_cards(), parsed):
        packed: dict[str, Any] = {
            "away_abbr": row["away"].get("abbr"),
            "home_abbr": row["home"].get("abbr"),
        }
        for side, list_cls in (
            ("away", "lineup__list is-visit"),
            ("home", "lineup__list is-home"),
        ):
            lineup_list = matchup_el.find("ul", {"class": list_cls})
            packed[side] = {
                "starters": scraper._ordered_expected_starters(lineup_list),
                "out": sorted(row[side].get("out") or []),
                "questionable": sorted(row[side].get("questionable") or []),
            }
        games.append(packed)
    slate_date = scraper.slate_date()
    return {
        "slate_date": None if slate_date is None else slate_date.isoformat(),
        "games": games,
    }


def _cached_slate() -> dict[str, Any] | None:
    now = time.time()
    date_et = datetime.now(ET).strftime("%Y-%m-%d")
    if (
        _cache["slate"] is not None
        and _cache["date_et"] == date_et
        and float(_cache["expires_at"]) > now
    ):
        return _cache["slate"]  # type: ignore[return-value]

    with _scrape_lock:
        now = time.time()
        date_et = datetime.now(ET).strftime("%Y-%m-%d")
        if (
            _cache["slate"] is not None
            and _cache["date_et"] == date_et
            and float(_cache["expires_at"]) > now
        ):
            return _cache["slate"]  # type: ignore[return-value]
        try:
            slate = _scrape_slate()
        except Exception:
            logger.warning("Rotowire starters scrape failed", exc_info=True)
            return None
        _cache["date_et"] = date_et
        _cache["expires_at"] = now + ROTOWIRE_TTL_SECONDS
        _cache["slate"] = slate
        _cache["by_abbr"] = _starters_by_abbr(slate)
        return slate


def _cached_by_abbr() -> dict[str, list[dict[str, str | None]]] | None:
    slate = _cached_slate()
    if slate is None:
        return None
    by_abbr = _cache.get("by_abbr")
    if isinstance(by_abbr, dict):
        return by_abbr  # type: ignore[return-value]
    return _starters_by_abbr(slate)


def _canon_abbr(abbrev: str) -> str:
    raw = str(abbrev or "").strip().upper()
    return _ESPN_TO_ROTOWIRE.get(raw, raw)


def _lookup_starters(
    by_abbr: dict[str, list[dict[str, str | None]]], abbrev: str
) -> list[dict[str, str | None]] | None:
    """Resolve starters, mapping ESPN tricodes (e.g. UTAH, GS) to RotoWire."""
    raw = str(abbrev or "").strip().upper()
    if not raw:
        return None
    canonical = _ESPN_TO_ROTOWIRE.get(raw, raw)
    for key in (canonical, raw):
        rows = by_abbr.get(key)
        if rows:
            return rows
    return None


def _same_team(left: str | None, right: str | None) -> bool:
    if not left or not right:
        return False
    return _canon_abbr(left) == _canon_abbr(right) or str(left).upper() == str(right).upper()


async def get_rotowire_slate() -> dict[str, Any] | None:
    """The cached slate scrape, or None when the scrape failed."""
    return await asyncio.to_thread(_cached_slate)


async def get_rotowire_game_lineup(
    *, away_abbr: str, home_abbr: str
) -> dict[str, Any] | None:
    """One matchup card: starters, out, questionable, and the slate date."""
    slate = await asyncio.to_thread(_cached_slate)
    if not slate:
        return None
    for game in slate.get("games") or []:
        if _same_team(game.get("away_abbr"), away_abbr) and _same_team(
            game.get("home_abbr"), home_abbr
        ):
            away = game.get("away") or {}
            home = game.get("home") or {}
            return {
                "slate_date": slate.get("slate_date"),
                "away_abbr": game.get("away_abbr"),
                "home_abbr": game.get("home_abbr"),
                "away": {
                    "starters": list(away.get("starters") or []),
                    "out": list(away.get("out") or []),
                    "questionable": list(away.get("questionable") or []),
                },
                "home": {
                    "starters": list(home.get("starters") or []),
                    "out": list(home.get("out") or []),
                    "questionable": list(home.get("questionable") or []),
                },
            }
    return None


async def get_rotowire_starters_for_matchup(
    *, away_abbr: str, home_abbr: str
) -> dict[str, list[dict[str, str | None]]] | None:
    by_abbr = await asyncio.to_thread(_cached_by_abbr)
    if not by_abbr:
        return None
    away = _lookup_starters(by_abbr, away_abbr)
    home = _lookup_starters(by_abbr, home_abbr)
    if not away or not home or len(away) != 5 or len(home) != 5:
        return None
    return {"away": away, "home": home}
