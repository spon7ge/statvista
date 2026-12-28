"""ESPN NFL roster identity for team-preview and league-wide lookup."""

from __future__ import annotations

import asyncio
import logging
import time
import unicodedata
from dataclasses import dataclass
from typing import Any, TypedDict

from app.core.outbound_cache import get_json
from app.domains.nfl.game_detail import last_name_from_full

logger = logging.getLogger(__name__)

# site.api.espn.com is often Akamai-403; site.web.api serves the same docs.
ESPN_TEAMS_URL = "https://site.web.api.espn.com/apis/site/v2/sports/football/nfl/teams"
ESPN_ROSTER_URL = (
    "https://site.web.api.espn.com/apis/site/v2/sports/football/nfl/teams/{team_id}/roster"
)
ESPN_TIMEOUT_SECONDS = 12.0
ROSTER_OUTBOUND_TTL_SECONDS = 900.0
TEAMS_OUTBOUND_TTL_SECONDS = 3600.0
INDEX_CACHE_TTL_SECONDS = 900
HEADSHOT_TMPL = "https://a.espncdn.com/i/headshots/nfl/players/full/{espn_id}.png"
_ESPN_HEADERS = {
    "Referer": "https://www.espn.com/nfl/",
    "Accept-Language": "en-US,en;q=0.9",
}
_ACTIVE_GROUPS = {"offense", "defense", "specialteam", "specialTeam"}
_INDEX_GROUPS = _ACTIVE_GROUPS | {"injuredReserveOrOut", "suspended"}
_index_cache: dict[str, Any] = {"expires_at": 0.0, "index": {}}


class NflRosterPlayer(TypedDict):
    espn_id: str
    position: str | None
    team_abbrev: str | None
    headshot_url: str | None
    name: str


@dataclass(frozen=True)
class NflRosterAthlete:
    player_id: str
    name: str
    short_name: str
    jersey: str | None
    position: str | None
    headshot_url: str | None
    last_name: str


def _text(value: Any) -> str | None:
    text = str(value or "").strip()
    return text or None


def _headshot_url(athlete: dict[str, Any]) -> str | None:
    headshot = athlete.get("headshot")
    if isinstance(headshot, dict):
        return _text(headshot.get("href"))
    return _text(headshot) if isinstance(headshot, str) else None


def _position(athlete: dict[str, Any]) -> str | None:
    position = athlete.get("position")
    return _text(position.get("abbreviation")) if isinstance(position, dict) else None


def _parse_roster_athletes(
    payload: dict[str, Any],
    *,
    allowed_groups: set[str],
) -> list[NflRosterAthlete]:
    parsed: list[NflRosterAthlete] = []
    seen: set[str] = set()
    allowed_lower = {name.lower() for name in allowed_groups}
    for group in payload.get("athletes") or []:
        if not isinstance(group, dict):
            continue
        group_name = str(group.get("position") or "").strip()
        if group_name not in allowed_groups and group_name.lower() not in allowed_lower:
            continue
        for athlete in group.get("items") or []:
            if not isinstance(athlete, dict):
                continue
            player_id = _text(athlete.get("id"))
            name = _text(athlete.get("displayName") or athlete.get("fullName"))
            if not player_id or not name or player_id in seen:
                continue
            seen.add(player_id)
            last_name = _text(athlete.get("lastName")) or last_name_from_full(name)
            parsed.append(
                NflRosterAthlete(
                    player_id=player_id,
                    name=name,
                    short_name=_text(athlete.get("shortName")) or name,
                    jersey=_text(athlete.get("jersey")),
                    position=_position(athlete),
                    headshot_url=_headshot_url(athlete),
                    last_name=last_name,
                )
            )
    return parsed


def parse_roster_athletes(payload: dict[str, Any]) -> list[NflRosterAthlete]:
    """Active game-roster athletes for team preview."""
    return _parse_roster_athletes(payload, allowed_groups=_ACTIVE_GROUPS)


def jersey_by_player_id(payload: dict[str, Any]) -> dict[str, str]:
    """Map ESPN athlete id to jersey. Depth charts omit jersey numbers."""
    jerseys: dict[str, str] = {}
    for athlete in parse_roster_athletes(payload):
        if athlete.jersey:
            jerseys[athlete.player_id] = athlete.jersey
    return jerseys


async def fetch_espn_roster(team_id: str) -> dict:
    url = ESPN_ROSTER_URL.format(team_id=team_id)
    payload = await get_json(
        f"espn:nfl:roster:{team_id}",
        url,
        ttl_seconds=ROSTER_OUTBOUND_TTL_SECONDS,
        timeout_seconds=ESPN_TIMEOUT_SECONDS,
        headers=_ESPN_HEADERS,
    )
    return payload if isinstance(payload, dict) else {}


def clear_nfl_player_index_cache() -> None:
    _index_cache["expires_at"] = 0.0
    _index_cache["index"] = {}


def headshot_url_for(espn_id: str) -> str:
    return HEADSHOT_TMPL.format(espn_id=str(espn_id).strip())


def _as_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def _as_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def team_entries_from_teams_payload(payload: dict) -> list[tuple[str, str]]:
    """Return (team_id, abbrev) pairs from ESPN teams endpoint."""
    out: list[tuple[str, str]] = []
    sports = _as_list(payload.get("sports"))
    leagues = _as_list(sports[0].get("leagues")) if sports else []
    teams = _as_list(leagues[0].get("teams")) if leagues else []
    for wrapper in teams:
        team = _as_dict(_as_dict(wrapper).get("team"))
        team_id = str(team.get("id") or "").strip()
        abbrev = str(team.get("abbreviation") or "").strip().upper() or None
        if team_id and abbrev:
            out.append((team_id, abbrev))
    return out


def norm_player_name(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.casefold().strip()


def league_roster_player_index(
    payload: dict,
    *,
    team_abbrev: str | None,
) -> dict[str, NflRosterPlayer]:
    """Index players from an ESPN NFL roster payload for league-wide lookup.

    Includes active groups plus injured reserve and suspended so slug lookup
    can identify current NFL players who have not appeared in ``player_week``.
    Team preview still uses ``parse_roster_athletes`` and stays game-roster-only.
    """
    index: dict[str, NflRosterPlayer] = {}
    collided: set[str] = set()
    for athlete in _parse_roster_athletes(payload, allowed_groups=_INDEX_GROUPS):
        key = norm_player_name(athlete.name)
        if not key or key in collided:
            continue
        existing = index.get(key)
        if existing is None:
            index[key] = {
                "espn_id": athlete.player_id,
                "position": athlete.position,
                "team_abbrev": (team_abbrev or None),
                "headshot_url": headshot_url_for(athlete.player_id),
                "name": athlete.name,
            }
            continue
        if existing["espn_id"] != athlete.player_id:
            # Two ESPN identities share this name; keeping the first hit would
            # make slug lookup resolve the wrong player.
            del index[key]
            collided.add(key)
    return index


async def build_nfl_player_index() -> dict[str, NflRosterPlayer]:
    teams_payload = await get_json(
        "espn:nfl:teams",
        ESPN_TEAMS_URL,
        ttl_seconds=TEAMS_OUTBOUND_TTL_SECONDS,
        timeout_seconds=ESPN_TIMEOUT_SECONDS,
        headers=_ESPN_HEADERS,
    )
    teams = team_entries_from_teams_payload(
        teams_payload if isinstance(teams_payload, dict) else {}
    )
    index: dict[str, NflRosterPlayer] = {}
    collided: set[str] = set()

    async def one(team_id: str, abbrev: str) -> None:
        try:
            payload = await get_json(
                f"espn:nfl:roster:{team_id}",
                ESPN_ROSTER_URL.format(team_id=team_id),
                ttl_seconds=ROSTER_OUTBOUND_TTL_SECONDS,
                timeout_seconds=ESPN_TIMEOUT_SECONDS,
                headers=_ESPN_HEADERS,
            )
        except Exception as exc:
            logger.warning("ESPN NFL roster %s failed: %s", team_id, exc)
            return
        for key, entry in league_roster_player_index(
            payload if isinstance(payload, dict) else {},
            team_abbrev=abbrev,
        ).items():
            if key in collided:
                continue
            previous = index.get(key)
            if previous is None:
                index[key] = entry
                continue
            if previous["espn_id"] != entry["espn_id"]:
                del index[key]
                collided.add(key)

    await asyncio.gather(*(one(tid, abbr) for tid, abbr in teams))
    return index


async def get_nfl_player_index() -> dict[str, NflRosterPlayer]:
    now = time.time()
    if float(_index_cache["expires_at"]) > now and _index_cache["index"]:
        return _index_cache["index"]  # type: ignore[return-value]
    try:
        index = await build_nfl_player_index()
    except Exception as exc:
        logger.warning("ESPN NFL player index unavailable: %s", exc)
        return {}
    _index_cache["index"] = index
    _index_cache["expires_at"] = now + INDEX_CACHE_TTL_SECONDS
    return index
