"""Build PPG / RPG / APG game-leader cards from an ESPN NBA summary."""

from __future__ import annotations

from typing import Literal, cast

from app.domains.betting.season_ranks import leader_stat
from app.domains.nba.schemas_game_detail import (
    GameDetailTeam,
    NbaGameLeaderCard,
    NbaGameLeaders,
)

GameLeaderKey = Literal["ppg", "rpg", "apg"]

GAME_LEADER_KEYS: tuple[GameLeaderKey, ...] = ("ppg", "rpg", "apg")

_LABEL: dict[GameLeaderKey, str] = {"ppg": "PPG", "rpg": "RPG", "apg": "APG"}

# ESPN category name → card key
_ESPN_STAT_TO_KEY: dict[str, GameLeaderKey] = {
    "pointsPerGame": "ppg",
    "reboundsPerGame": "rpg",
    "assistsPerGame": "apg",
}


_GENERATION_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def last_name_from_full(full_name: str) -> str:
    parts = full_name.strip().split()
    while len(parts) > 1 and parts[-1].rstrip(".").lower() in _GENERATION_SUFFIXES:
        parts.pop()
    return parts[-1] if parts else full_name


def _parse_value(raw: str) -> float | None:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _headshot_url(athlete: dict) -> str | None:
    headshot = athlete.get("headshot")
    if isinstance(headshot, dict):
        href = str(headshot.get("href") or "").strip()
        return href or None
    if isinstance(headshot, str):
        return headshot.strip() or None
    return None


def _candidate_for_team(
    blocks: list,
    *,
    team_id: str,
    team_abbrev: str,
    side: Literal["away", "home"],
    key: GameLeaderKey,
    ranks: dict | None = None,
) -> NbaGameLeaderCard | None:
    espn_names = {name for name, k in _ESPN_STAT_TO_KEY.items() if k == key}
    for block in blocks:
        if str((block.get("team") or {}).get("id") or "") != team_id:
            continue
        for cat in block.get("leaders") or []:
            if str(cat.get("name") or "") not in espn_names:
                continue
            entry = (cat.get("leaders") or [None])[0] or {}
            athlete = entry.get("athlete") or {}
            name = str(athlete.get("displayName") or "").strip()
            value = str(entry.get("displayValue") or "").strip()
            if not name or not value:
                return None
            player_id = str(athlete.get("id") or "").strip()
            rank_raw = entry.get("rank")
            rank: int | None
            try:
                rank = int(rank_raw) if rank_raw is not None else None
            except (TypeError, ValueError):
                rank = None
            if ranks:
                our_value, our_rank = leader_stat(ranks, name, key)
                if our_value:
                    value = our_value
                if our_rank is not None:
                    rank = our_rank
            return NbaGameLeaderCard(
                key=key,
                label=_LABEL[key],
                rank=rank,
                value=value,
                player_id=player_id,
                last_name=last_name_from_full(name),
                name=name,
                team_abbrev=team_abbrev,
                side=side,
                headshot_url=_headshot_url(athlete),
            )
    return None


def _pick_better(
    away_card: NbaGameLeaderCard | None,
    home_card: NbaGameLeaderCard | None,
) -> NbaGameLeaderCard | None:
    if away_card is None:
        return home_card
    if home_card is None:
        return away_card
    away_val = _parse_value(away_card.value)
    home_val = _parse_value(home_card.value)
    if away_val is None and home_val is None:
        return away_card
    if away_val is None:
        return home_card
    if home_val is None:
        return away_card
    # Higher average wins; away wins ties for stable selection.
    return away_card if away_val >= home_val else home_card


def cards_from_rank_picks(
    picks: list[dict],
    identities: dict[str, dict[str, str | None]],
) -> NbaGameLeaders | None:
    """Turn ranks-file picks into cards. Identity comes from the summary index."""
    if not picks:
        return None
    cards: list[NbaGameLeaderCard] = []
    for pick in picks:
        identity = identities.get(str(pick.get("player_key") or "")) or {}
        player_id = str(identity.get("player_id") or "")
        headshot = identity.get("headshot_url")
        cards.append(
            NbaGameLeaderCard(
                key=pick["key"],
                label=str(pick["label"]),
                rank=pick.get("rank"),
                value=str(pick["value"]),
                player_id=player_id,
                last_name=last_name_from_full(str(pick.get("name") or "")),
                name=str(pick.get("name") or ""),
                team_abbrev=str(pick["team_abbrev"]),
                side=pick["side"],
                headshot_url=headshot if isinstance(headshot, str) else None,
            )
        )
    return NbaGameLeaders(leaders=cards)


def build_game_leaders_from_summary(
    payload: dict,
    away: GameDetailTeam,
    home: GameDetailTeam,
    ranks: dict | None = None,
) -> NbaGameLeaders | None:
    """Pick the better of away vs home season leaders for PPG / RPG / APG."""
    blocks = payload.get("leaders")
    if not isinstance(blocks, list) or not blocks:
        return None

    cards: list[NbaGameLeaderCard] = []
    for key in GAME_LEADER_KEYS:
        away_card = _candidate_for_team(
            blocks,
            team_id=away.id,
            team_abbrev=away.abbrev,
            side="away",
            key=key,
            ranks=ranks,
        )
        home_card = _candidate_for_team(
            blocks,
            team_id=home.id,
            team_abbrev=home.abbrev,
            side="home",
            key=key,
            ranks=ranks,
        )
        winner = _pick_better(away_card, home_card)
        if winner is not None:
            cards.append(cast(NbaGameLeaderCard, winner))

    if not cards:
        return None
    return NbaGameLeaders(leaders=cards)
