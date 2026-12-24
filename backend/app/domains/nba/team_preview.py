"""Assemble Away/Home team-preview payload for an NBA game.

The roster (name, jersey, position, headshot, ESPN id) comes from ESPN.
Season averages and leader cards come from the nightly ranks file, joined
by player name. A missing ranks file leaves the stats blank.
"""

from __future__ import annotations

import logging
from typing import Literal

from app.domains.betting.season_ranks import (
    load_player_ranks,
    player_entry,
    preview_leader_rows,
    roster_stat_fields,
)
from app.domains.nba.game_detail import get_game_detail, is_valid_espn_event_id
from app.domains.nba.schemas_game_detail import GameDetailTeam
from app.domains.nba.schemas_team_preview import (
    NbaTeamLeaderCard,
    NbaTeamPreviewResponse,
    NbaTeamPreviewTeam,
    NbaTeamRosterRow,
)
from app.providers.espn.athlete_season_stats import fetch_games_started
from app.providers.espn.nba_roster import fetch_espn_roster, headshot_url_for
from app.providers.espn.nba_team_player_stats import parse_roster_athletes

logger = logging.getLogger(__name__)


def _preview_team(team: GameDetailTeam) -> NbaTeamPreviewTeam:
    return NbaTeamPreviewTeam(
        id=team.id,
        abbrev=team.abbrev,
        name=team.name,
        logo_url=team.logo_url,
    )


def _pts_order(row: NbaTeamRosterRow) -> tuple[int, float, str]:
    try:
        return (0, -float(row.pts or ""), row.name)
    except (TypeError, ValueError):
        return (1, 0.0, row.name)


async def get_nba_team_preview(
    espn_event_id: str,
    side: Literal["away", "home"],
) -> NbaTeamPreviewResponse:
    if not is_valid_espn_event_id(espn_event_id):
        raise LookupError("Game not found")

    detail = await get_game_detail(espn_event_id)
    team = detail.away if side == "away" else detail.home
    athletes = []
    try:
        payload = await fetch_espn_roster(team.id)
        athletes = parse_roster_athletes(payload if isinstance(payload, dict) else {})
    except Exception as exc:
        logger.warning("NBA team roster failed for %s: %s", team.id, exc)

    try:
        players = load_player_ranks("nba")
    except Exception as exc:
        logger.warning("NBA season ranks unavailable: %s", exc)
        players = {}

    started: dict[str, int] = {}
    try:
        started = await fetch_games_started(
            "nba", [athlete.player_id for athlete in athletes]
        )
    except Exception as exc:
        logger.warning("NBA games started unavailable: %s", exc)

    roster = [
        NbaTeamRosterRow(
            player_id=athlete.player_id,
            name=athlete.name,
            jersey=athlete.jersey,
            position=athlete.position,
            headshot_url=athlete.headshot_url,
            gs=started.get(athlete.player_id),
            **roster_stat_fields(player_entry(players, athlete.name)),
        )
        for athlete in athletes
    ]
    roster.sort(key=_pts_order)
    by_name = {athlete.name: athlete for athlete in athletes}
    leaders: list[NbaTeamLeaderCard] = []
    for row in preview_leader_rows(players, [athlete.name for athlete in athletes]):
        athlete = by_name.get(str(row["name"]))
        if athlete is None:
            continue
        leaders.append(
            NbaTeamLeaderCard(
                key=row["key"],
                label=str(row["label"]),
                rank=row["rank"],
                value=str(row["value"]),
                player_id=athlete.player_id,
                last_name=athlete.last_name,
                name=athlete.name,
                headshot_url=headshot_url_for(athlete.player_id),
            )
        )

    return NbaTeamPreviewResponse(
        side=side,
        team=_preview_team(team),
        leaders=leaders,
        roster=roster,
    )
