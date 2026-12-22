"""Assemble Away/Home team-preview payload for an NFL game.

Roster identity comes from ESPN. Season totals come from the weekly nflverse
player_reg table, joined by ESPN athlete id through the cached roster map.
A missing cache leaves the stats blank.
"""

from __future__ import annotations

import logging
from typing import Any, Literal

from app.domains.betting.nfl_log_cache import load_nfl_table
from app.domains.nfl.game_detail import get_game_detail, is_valid_espn_event_id
from app.domains.nfl.schemas_game_detail import NflGameDetailTeam
from app.domains.nfl.schemas_team_preview import (
    NflTeamLeaderCard,
    NflTeamPreviewResponse,
    NflTeamPreviewTeam,
    NflTeamRosterRow,
    TeamLeaderKey,
)
from app.providers.espn.nfl_roster import fetch_espn_roster, parse_roster_athletes

logger = logging.getLogger(__name__)

_LEADER_SPECS: tuple[tuple[TeamLeaderKey, str, str, bool], ...] = (
    ("pass_yds", "PASS", "passing_yards", False),
    ("rush_yds", "RUSH", "rushing_yards", False),
    ("rec_yds", "REC", "receiving_yards", False),
    ("sacks", "SACK", "def_sacks", False),
    ("tackles", "TKL", "tackles", False),
)


def _preview_team(team: NflGameDetailTeam) -> NflTeamPreviewTeam:
    return NflTeamPreviewTeam(
        id=team.id,
        abbrev=team.abbrev,
        name=team.name,
        logo_url=team.logo_url,
    )


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _fmt_number(value: Any) -> str | None:
    number = _as_float(value)
    if number is None:
        return None
    if float(number).is_integer():
        return str(int(number))
    return f"{number:.1f}"


def _fmt_rate(value: float | None) -> str | None:
    if value is None:
        return None
    return f"{value:.1f}"


def _ratio(numer: Any, denom: Any) -> float | None:
    top = _as_float(numer)
    bottom = _as_float(denom)
    if top is None or bottom is None or bottom == 0:
        return None
    return top / bottom


def _passer_rating(
    completions: Any,
    attempts: Any,
    yards: Any,
    touchdowns: Any,
    interceptions: Any,
) -> str | None:
    att = _as_float(attempts)
    if att is None or att <= 0:
        return None
    cmp_ = _as_float(completions) or 0.0
    yds = _as_float(yards) or 0.0
    tds = _as_float(touchdowns) or 0.0
    ints = _as_float(interceptions) or 0.0
    a = max(0.0, min(2.375, ((cmp_ / att) - 0.3) * 5))
    b = max(0.0, min(2.375, ((yds / att) - 3) * 0.25))
    c = max(0.0, min(2.375, (tds / att) * 20))
    d = max(0.0, min(2.375, 2.375 - ((ints / att) * 25)))
    return _fmt_rate(((a + b + c + d) / 6) * 100)


def _sum_known(*values: Any) -> float | None:
    numbers = [_as_float(value) for value in values]
    if all(number is None for number in numbers):
        return None
    return sum(number or 0.0 for number in numbers)


def _longest_by_player(
    frame: Any,
    player_col: str,
    mask_col: str,
) -> dict[str, float]:
    longest: dict[str, float] = {}
    if player_col not in frame.columns or "yards_gained" not in frame.columns:
        return longest
    rows = frame
    if "season_type" in frame.columns:
        rows = frame.filter(frame["season_type"] == "REG")
    if mask_col in rows.columns:
        rows = rows.filter(rows[mask_col] == 1)
    for row in rows.iter_rows(named=True):
        player_id = str(row.get(player_col) or "").strip()
        yards = _as_float(row.get("yards_gained"))
        if not player_id or yards is None:
            continue
        previous = longest.get(player_id)
        if previous is None or yards > previous:
            longest[player_id] = yards
    return longest


def _longest_int_returns(frame: Any) -> dict[str, float]:
    longest: dict[str, float] = {}
    if (
        "interception_player_id" not in frame.columns
        or "return_yards" not in frame.columns
    ):
        return longest
    rows = frame
    if "season_type" in frame.columns:
        rows = frame.filter(frame["season_type"] == "REG")
    if "interception" in rows.columns:
        rows = rows.filter(rows["interception"] == 1)
    for row in rows.iter_rows(named=True):
        player_id = str(row.get("interception_player_id") or "").strip()
        yards = _as_float(row.get("return_yards"))
        if not player_id or yards is None:
            continue
        previous = longest.get(player_id)
        if previous is None or yards > previous:
            longest[player_id] = yards
    return longest


def _longest_maps() -> tuple[
    dict[str, float], dict[str, float], dict[str, float], dict[str, float]
]:
    try:
        frame = load_nfl_table("pbp")
    except Exception as exc:
        logger.warning("NFL play-by-play cache unavailable: %s", exc)
        return {}, {}, {}, {}
    return (
        _longest_by_player(frame, "passer_player_id", "complete_pass"),
        _longest_by_player(frame, "rusher_player_id", "rush_attempt"),
        _longest_by_player(frame, "receiver_player_id", "complete_pass"),
        _longest_int_returns(frame),
    )


def _espn_to_gsis() -> dict[str, str]:
    try:
        frame = load_nfl_table("rosters")
    except Exception as exc:
        logger.warning("NFL roster cache unavailable: %s", exc)
        return {}
    mapping: dict[str, str] = {}
    for row in frame.iter_rows(named=True):
        espn_id = str(row.get("espn_id") or "").strip()
        gsis_id = str(row.get("gsis_id") or "").strip()
        if espn_id and gsis_id:
            mapping[espn_id] = gsis_id
    return mapping


def _player_reg_index() -> dict[str, dict[str, Any]]:
    try:
        frame = load_nfl_table("player_reg")
    except Exception as exc:
        logger.warning("NFL player season cache unavailable: %s", exc)
        return {}
    index: dict[str, dict[str, Any]] = {}
    for row in frame.iter_rows(named=True):
        player_id = str(row.get("player_id") or "").strip()
        if not player_id:
            continue
        solo = _as_float(row.get("def_tackles_solo")) or 0.0
        assists = _as_float(row.get("def_tackle_assists")) or 0.0
        payload = dict(row)
        payload["tackles"] = solo + assists
        index[player_id] = payload
    return index


def _rank_maps(players: dict[str, dict[str, Any]]) -> dict[str, dict[str, int]]:
    ranks: dict[str, dict[str, int]] = {}
    for _key, _label, field, _lower in _LEADER_SPECS:
        scored: list[tuple[float, str]] = []
        for player_id, row in players.items():
            value = _as_float(row.get(field))
            if value is None:
                continue
            scored.append((value, player_id))
        scored.sort(key=lambda item: (-item[0], item[1]))
        field_ranks: dict[str, int] = {}
        last_value: float | None = None
        last_rank = 0
        for index, (value, player_id) in enumerate(scored, start=1):
            if last_value is None or value != last_value:
                last_rank = index
                last_value = value
            field_ranks[player_id] = last_rank
        ranks[field] = field_ranks
    return ranks


def _roster_sort_key(row: NflTeamRosterRow) -> tuple[int, float, str]:
    for raw in (row.pass_yds, row.rush_yds, row.rec_yds, row.tackles, row.sacks):
        value = _as_float(raw)
        if value:
            return (0, -value, row.name)
    return (1, 0.0, row.name)


_EMPTY_STATS: dict[str, Any] = {
    "gp": None,
    "pass_cmp": None,
    "pass_att": None,
    "pass_pct": None,
    "pass_att_g": None,
    "pass_yds": None,
    "pass_avg": None,
    "pass_yds_g": None,
    "pass_td": None,
    "ints": None,
    "pass_rtg": None,
    "pass_td_pct": None,
    "pass_int_pct": None,
    "pass_lng": None,
    "pass_sck": None,
    "pass_sck_yds": None,
    "rush_att": None,
    "rush_att_g": None,
    "rush_yds": None,
    "rush_ypc": None,
    "rush_yds_g": None,
    "rush_td": None,
    "rush_lng": None,
    "rec": None,
    "rec_tgt": None,
    "rec_g": None,
    "rec_yds": None,
    "rec_avg": None,
    "rec_yds_g": None,
    "rec_td": None,
    "rec_lng": None,
    "scrim_plays": None,
    "scrim_yds": None,
    "tackles": None,
    "sacks": None,
    "def_tkl": None,
    "def_ast": None,
    "def_comb": None,
    "def_tfl": None,
    "def_pdef": None,
    "def_int": None,
    "def_int_yds": None,
    "def_int_avg": None,
    "def_td": None,
    "def_int_lng": None,
}


def _stat_row(
    athlete_id: str,
    stats: dict[str, Any] | None,
    *,
    pass_lng: float | None = None,
    rush_lng: float | None = None,
    rec_lng: float | None = None,
    def_int_lng: float | None = None,
) -> dict[str, Any]:
    del athlete_id
    if not stats:
        return dict(_EMPTY_STATS)
    games = stats.get("games")
    completions = stats.get("completions")
    attempts = stats.get("attempts")
    pass_yds = stats.get("passing_yards")
    pass_td = stats.get("passing_tds")
    ints = stats.get("passing_interceptions")
    carries = stats.get("carries")
    rush_yds = stats.get("rushing_yards")
    receptions = stats.get("receptions")
    rec_yds = stats.get("receiving_yards")
    sack_yards = _as_float(stats.get("sack_yards_lost"))
    solo = stats.get("def_tackles_solo")
    assists = stats.get("def_tackle_assists")
    combined = _sum_known(solo, assists)
    interceptions = stats.get("def_interceptions")
    int_yds = stats.get("def_interception_yards")
    return {
        "gp": _as_int(games),
        "pass_cmp": _fmt_number(completions),
        "pass_att": _fmt_number(attempts),
        "pass_pct": _fmt_rate(
            None if (ratio := _ratio(completions, attempts)) is None else ratio * 100
        ),
        "pass_att_g": _fmt_rate(_ratio(attempts, games)),
        "pass_yds": _fmt_number(pass_yds),
        "pass_avg": _fmt_rate(_ratio(pass_yds, attempts)),
        "pass_yds_g": _fmt_rate(_ratio(pass_yds, games)),
        "pass_td": _fmt_number(pass_td),
        "ints": _fmt_number(ints),
        "pass_rtg": _passer_rating(completions, attempts, pass_yds, pass_td, ints),
        "pass_td_pct": _fmt_rate(
            None if (ratio := _ratio(pass_td, attempts)) is None else ratio * 100
        ),
        "pass_int_pct": _fmt_rate(
            None if (ratio := _ratio(ints, attempts)) is None else ratio * 100
        ),
        "pass_lng": _fmt_number(pass_lng),
        "pass_sck": _fmt_number(stats.get("sacks_suffered")),
        "pass_sck_yds": _fmt_number(None if sack_yards is None else abs(sack_yards)),
        "rush_att": _fmt_number(carries),
        "rush_att_g": _fmt_rate(_ratio(carries, games)),
        "rush_yds": _fmt_number(rush_yds),
        "rush_ypc": _fmt_rate(_ratio(rush_yds, carries)),
        "rush_yds_g": _fmt_rate(_ratio(rush_yds, games)),
        "rush_td": _fmt_number(stats.get("rushing_tds")),
        "rush_lng": _fmt_number(rush_lng),
        "rec": _fmt_number(receptions),
        "rec_tgt": _fmt_number(stats.get("targets")),
        "rec_g": _fmt_rate(_ratio(receptions, games)),
        "rec_yds": _fmt_number(rec_yds),
        "rec_avg": _fmt_rate(_ratio(rec_yds, receptions)),
        "rec_yds_g": _fmt_rate(_ratio(rec_yds, games)),
        "rec_td": _fmt_number(stats.get("receiving_tds")),
        "rec_lng": _fmt_number(rec_lng),
        "scrim_plays": _fmt_number(_sum_known(carries, receptions)),
        "scrim_yds": _fmt_number(_sum_known(rush_yds, rec_yds)),
        "tackles": _fmt_number(combined if combined is not None else stats.get("tackles")),
        "sacks": _fmt_number(stats.get("def_sacks")),
        "def_tkl": _fmt_number(solo),
        "def_ast": _fmt_number(assists),
        "def_comb": _fmt_number(combined),
        "def_tfl": _fmt_number(stats.get("def_tackles_for_loss")),
        "def_pdef": _fmt_number(stats.get("def_pass_defended")),
        "def_int": _fmt_number(interceptions),
        "def_int_yds": _fmt_number(int_yds),
        "def_int_avg": _fmt_rate(_ratio(int_yds, interceptions)),
        "def_td": _fmt_number(stats.get("def_tds")),
        "def_int_lng": _fmt_number(def_int_lng),
    }


async def get_nfl_team_preview(
    espn_event_id: str,
    side: Literal["away", "home"],
) -> NflTeamPreviewResponse:
    if not is_valid_espn_event_id(espn_event_id):
        raise LookupError("Game not found")

    detail = await get_game_detail(espn_event_id)
    team = detail.away if side == "away" else detail.home
    athletes = []
    try:
        payload = await fetch_espn_roster(team.id)
        athletes = parse_roster_athletes(payload if isinstance(payload, dict) else {})
    except Exception as exc:
        logger.warning("NFL team roster failed for %s: %s", team.id, exc)

    espn_to_gsis = _espn_to_gsis()
    players = _player_reg_index()
    ranks = _rank_maps(players) if players else {}
    pass_lng, rush_lng, rec_lng, def_int_lng = _longest_maps()

    roster: list[NflTeamRosterRow] = []
    by_id = {athlete.player_id: athlete for athlete in athletes}
    for athlete in athletes:
        gsis_id = espn_to_gsis.get(athlete.player_id)
        stats = players.get(gsis_id) if gsis_id else None
        roster.append(
            NflTeamRosterRow(
                player_id=athlete.player_id,
                name=athlete.short_name,
                jersey=athlete.jersey,
                position=athlete.position,
                headshot_url=athlete.headshot_url,
                **_stat_row(
                    athlete.player_id,
                    stats,
                    pass_lng=pass_lng.get(gsis_id) if gsis_id else None,
                    rush_lng=rush_lng.get(gsis_id) if gsis_id else None,
                    rec_lng=rec_lng.get(gsis_id) if gsis_id else None,
                    def_int_lng=def_int_lng.get(gsis_id) if gsis_id else None,
                ),
            )
        )
    roster.sort(key=_roster_sort_key)

    leaders: list[NflTeamLeaderCard] = []
    team_gsis = {
        espn_to_gsis[athlete.player_id]
        for athlete in athletes
        if athlete.player_id in espn_to_gsis
    }
    for key, label, field, _lower in _LEADER_SPECS:
        best_id: str | None = None
        best_value: float | None = None
        for gsis_id in team_gsis:
            value = _as_float((players.get(gsis_id) or {}).get(field))
            if value is None:
                continue
            if best_value is None or value > best_value:
                best_value = value
                best_id = gsis_id
        if best_id is None or best_value is None:
            continue
        athlete = next(
            (
                by_id[espn_id]
                for espn_id, gsis_id in espn_to_gsis.items()
                if gsis_id == best_id and espn_id in by_id
            ),
            None,
        )
        if athlete is None:
            continue
        leaders.append(
            NflTeamLeaderCard(
                key=key,
                label=label,
                rank=(ranks.get(field) or {}).get(best_id),
                value=_fmt_number(best_value) or str(best_value),
                player_id=athlete.player_id,
                last_name=athlete.last_name,
                headshot_url=athlete.headshot_url,
            )
        )

    return NflTeamPreviewResponse(
        side=side,
        team=_preview_team(team),
        leaders=leaders,
        roster=roster,
    )
