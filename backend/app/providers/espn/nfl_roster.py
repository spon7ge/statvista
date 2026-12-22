"""ESPN NFL roster identity for team-preview."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.outbound_cache import get_json
from app.domains.nfl.game_detail import last_name_from_full

ESPN_ROSTER_URL = (
    "https://site.web.api.espn.com/apis/site/v2/sports/football/nfl/teams/{team_id}/roster"
)
ESPN_TIMEOUT_SECONDS = 12.0
ROSTER_OUTBOUND_TTL_SECONDS = 900.0
_ESPN_HEADERS = {
    "Referer": "https://www.espn.com/nfl/",
    "Accept-Language": "en-US,en;q=0.9",
}
_ACTIVE_GROUPS = {"offense", "defense", "specialteam", "specialTeam"}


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


def parse_roster_athletes(payload: dict[str, Any]) -> list[NflRosterAthlete]:
    parsed: list[NflRosterAthlete] = []
    seen: set[str] = set()
    for group in payload.get("athletes") or []:
        if not isinstance(group, dict):
            continue
        group_name = str(group.get("position") or "").strip()
        if group_name not in _ACTIVE_GROUPS and group_name.lower() not in {
            "offense",
            "defense",
            "specialteam",
        }:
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
