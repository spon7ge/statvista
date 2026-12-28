from __future__ import annotations

import asyncio
import logging
import re
import time
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from app.domains.betting.player_match_keys import match_player_key
from app.domains.betting.season_log_aggregates import team_form
from app.domains.betting.season_log_cache import read_cached_logs, season_logs_status
from app.domains.nba.hot_streaks import pick_hot_streaks
from app.domains.betting.season_ranks import (
    game_leader_picks,
    summary_athlete_index,
    team_lines_for_game,
)
from app.domains.nba.game_leaders import cards_from_rank_picks
from app.providers.espn.nba_roster import get_nba_player_index, headshot_url_for
from app.domains.nba.schemas_game_detail import (
    GameDetailBoxScore,
    GameDetailBoxScorePlayer,
    GameDetailInjuries,
    GameDetailInjury,
    GameDetailLatestPlay,
    GameDetailLineScore,
    GameDetailMatchupPrediction,
    GameDetailOfficial,
    GameDetailPlay,
    GameDetailProjectedStarters,
    GameDetailSeasonLeader,
    GameDetailSeasonLeaders,
    GameDetailShot,
    GameDetailStarter,
    GameDetailTeam,
    GameDetailTeamStat,
    GameDetailWinProbability,
    GameDetailWinProbabilityPoint,
    NbaGameDetail,
    NbaGameLeaders,
    NbaHotStreakPlayer,
    NbaHotStreaks,
    NbaSeasonTeamStatLine,
    NbaSeasonTeamStatsPair,
)
from app.domains.nba.schemas_scoreboard import GameStatus
from app.domains.nba.scoreboard import get_scoreboard_for_date
from app.domains.nba.team_colors import team_color as palette_team_color
from app.providers.espn.nba_roster import (
    RosterStarter,
    enrich_starters,
    get_roster_index,
)
from app.providers.rotowire.nba_lineups import get_rotowire_starters_for_matchup

logger = logging.getLogger(__name__)

ET = ZoneInfo("America/New_York")

ESPN_SUMMARY_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary"
)
ESPN_TIMEOUT_SECONDS = 8.0

FALLBACK_AWAY_COLOR = "#7C3AED"
FALLBACK_HOME_COLOR = "#EA580C"

_cache: dict[str, dict] = {}
_fetch_locks: dict[str, asyncio.Lock] = {}
_fetch_locks_loop: asyncio.AbstractEventLoop | None = None

_EVENT_ID_PATTERN = re.compile(r"^\d{6,12}$")
_NOT_FOUND_CACHE_TTL_SECONDS = 45

_ESPN_NON_RESULT_LABELS = {
    "STATUS_POSTPONED": "Postponed",
    "STATUS_CANCELED": "Canceled",
    "STATUS_CANCELLED": "Canceled",
    "STATUS_SUSPENDED": "Suspended",
    "STATUS_DELAYED": "Delayed",
}


def clear_game_detail_cache() -> None:
    _cache.clear()
    _fetch_locks.clear()


def is_valid_espn_event_id(espn_event_id: str) -> bool:
    return bool(_EVENT_ID_PATTERN.match(espn_event_id))


def _cache_not_found(espn_event_id: str, *, now: float) -> None:
    _cache[espn_event_id] = {
        "not_found": True,
        "expires_at": now + _NOT_FOUND_CACHE_TTL_SECONDS,
    }


def cache_ttl_seconds(detail: NbaGameDetail) -> int:
    if detail.status in ("live", "halftime"):
        return 6
    return 60


def _fresh_cache_entry(espn_event_id: str) -> dict | None:
    cached = _cache.get(espn_event_id)
    if cached and cached["expires_at"] > time.time():
        return cached
    return None


def _game_fetch_lock(espn_event_id: str) -> asyncio.Lock:
    """One in-flight ESPN fetch per game. Recreated if the event loop changes."""
    global _fetch_locks_loop
    loop = asyncio.get_running_loop()
    if _fetch_locks_loop is not loop:
        _fetch_locks.clear()
        _fetch_locks_loop = loop
    lock = _fetch_locks.get(espn_event_id)
    if lock is None:
        lock = asyncio.Lock()
        _fetch_locks[espn_event_id] = lock
    return lock


async def fetch_espn_summary(espn_event_id: str) -> dict:
    async with httpx.AsyncClient(timeout=ESPN_TIMEOUT_SECONDS) as client:
        response = await client.get(
            ESPN_SUMMARY_URL, params={"event": espn_event_id}
        )
        response.raise_for_status()
        return response.json()


def _is_not_found_payload(payload: dict) -> bool:
    header = payload.get("header")
    if not isinstance(header, dict):
        return True

    competitions = header.get("competitions")
    if not isinstance(competitions, list) or not competitions:
        return True

    competition = competitions[0]
    competitors = (
        competition.get("competitors") if isinstance(competition, dict) else None
    )
    if not isinstance(competitors, list):
        return True

    teams = {
        competitor.get("homeAway"): competitor
        for competitor in competitors
        if isinstance(competitor, dict)
    }
    for side in ("away", "home"):
        team = (teams.get(side) or {}).get("team")
        if not isinstance(team, dict) or not any(
            team.get(field) for field in ("id", "abbreviation", "displayName")
        ):
            return True
    return False


def _cached_game_detail(espn_event_id: str) -> NbaGameDetail | None:
    cached = _fresh_cache_entry(espn_event_id)
    if cached is None:
        return None
    if cached.get("not_found"):
        raise LookupError(espn_event_id)
    return cached["response"]


async def get_game_detail(espn_event_id: str) -> NbaGameDetail:
    cached = _cached_game_detail(espn_event_id)
    if cached is not None:
        return cached

    async with _game_fetch_lock(espn_event_id):
        cached = _cached_game_detail(espn_event_id)
        if cached is not None:
            return cached
        return await _refresh_game_detail(espn_event_id)


async def _refresh_game_detail(espn_event_id: str) -> NbaGameDetail:
    now = time.time()
    cached = _cache.get(espn_event_id)
    # A stale positive cache entry is still usable as a stale-while-error
    # fallback below; a stale/expired negative entry is not.
    stale_fallback = cached if cached and not cached.get("not_found") else None

    if not is_valid_espn_event_id(espn_event_id):
        _cache_not_found(espn_event_id, now=now)
        raise LookupError(espn_event_id)

    try:
        payload = await fetch_espn_summary(espn_event_id)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (400, 404):
            _cache_not_found(espn_event_id, now=now)
            raise LookupError(espn_event_id) from exc
        if stale_fallback:
            return stale_fallback["response"]
        raise
    except Exception:
        if stale_fallback:
            return stale_fallback["response"]
        raise

    if _is_not_found_payload(payload):
        _cache_not_found(espn_event_id, now=now)
        raise LookupError(espn_event_id)

    status_block = (
        ((payload.get("header") or {}).get("competitions") or [{}])[0].get("status")
        or {}
    )
    status, _ = _detail_status(status_block)
    away_id, home_id = _competitor_team_ids(payload)
    prior_game_summaries: dict[str, dict] | None = None
    projected_starters: GameDetailProjectedStarters | None = None
    if status == "scheduled" and away_id and home_id:
        projected_starters = await _projected_starters_from_rotowire(
            payload, away_id=away_id, home_id=home_id
        )
        if projected_starters is None:
            prior_game_summaries = await _fetch_prior_game_summaries(
                payload, away_id=away_id, home_id=home_id
            )

    try:
        detail = normalize_espn_summary(
            payload,
            espn_event_id=espn_event_id,
            fetched_at=datetime.now(ET).isoformat(),
            prior_game_summaries=prior_game_summaries,
            projected_starters=projected_starters,
        )
    except Exception:
        if stale_fallback:
            return stale_fallback["response"]
        raise

    try:
        detail = attach_record_last10(
            detail,
            records_from_team_logs(
                [
                    (detail.away.id, detail.away.abbrev),
                    (detail.home.id, detail.home.abbrev),
                ],
                list(read_cached_logs("nba").get("team_base") or []),
                before=_tip_date(detail.game_date),
            ),
        )
    except Exception as exc:
        logger.warning(
            "NBA standings record/last10 unavailable for game %s: %s",
            espn_event_id,
            exc,
        )

    try:
        detail = await attach_espn_scoreboard_records(detail, payload)
    except Exception as exc:
        logger.warning(
            "NBA ESPN records unavailable for game %s: %s",
            espn_event_id,
            exc,
        )

    if detail.status == "scheduled":
        try:
            detail = await _attach_season_team_stats(detail)
        except Exception as exc:
            logger.warning(
                "NBA season team stats unavailable for game %s: %s",
                espn_event_id,
                exc,
            )
        try:
            detail = await _attach_game_leaders(detail, payload)
        except Exception as exc:
            logger.warning(
                "NBA game leaders unavailable for game %s: %s",
                espn_event_id,
                exc,
            )
        try:
            detail = await _attach_hot_streaks(detail)
        except Exception as exc:
            logger.warning(
                "NBA hot streaks unavailable for game %s: %s",
                espn_event_id,
                exc,
            )

    _cache[espn_event_id] = {
        "response": detail,
        "expires_at": now + cache_ttl_seconds(detail),
    }
    return detail


def _tip_date(game_date: str | None) -> date:
    text = (game_date or "")[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return datetime.now(ET).date()


def _competition_et_date(payload: dict) -> str | None:
    header = payload.get("header") or {}
    competitions = header.get("competitions") if isinstance(header, dict) else None
    if not isinstance(competitions, list) or not competitions:
        return None
    raw = competitions[0].get("date") if isinstance(competitions[0], dict) else None
    if not isinstance(raw, str) or not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ET)
    return parsed.astimezone(ET).date().isoformat()


async def attach_espn_scoreboard_records(
    detail: NbaGameDetail,
    payload: dict,
) -> NbaGameDetail:
    """Prefer ESPN scoreboard records so the live header matches the slate."""
    date_et = _competition_et_date(payload)
    if not date_et:
        return detail
    board = await get_scoreboard_for_date(date_et)
    for game in board.games:
        if game.espn_event_id != detail.espn_event_id:
            continue
        return detail.model_copy(
            update={
                "away": detail.away.model_copy(
                    update={"record": game.away.record or detail.away.record}
                ),
                "home": detail.home.model_copy(
                    update={"record": game.home.record or detail.home.record}
                ),
            }
        )
    return detail


def records_from_team_logs(
    teams: list[tuple[str, str]],
    rows: list[dict[str, Any]],
    *,
    before: date,
) -> dict[str, tuple[str | None, str | None]]:
    """Map an ESPN team id to its record and last 10 from the nightly logs."""
    mapping: dict[str, tuple[str | None, str | None]] = {}
    for team_id, abbrev in teams:
        form = team_form(rows, abbrev, before=before)
        mapping[team_id] = (form["record"], form["last_10"])
    return mapping


def attach_record_last10(
    detail: NbaGameDetail,
    mapping: dict[str, tuple[str | None, str | None]],
) -> NbaGameDetail:
    """Soft-merge standings record + last-10 onto game detail teams."""
    away_rec, away_l10 = mapping.get(detail.away.id, (None, None))
    home_rec, home_l10 = mapping.get(detail.home.id, (None, None))
    return detail.model_copy(
        update={
            "away": detail.away.model_copy(
                update={"record": away_rec, "last_10": away_l10}
            ),
            "home": detail.home.model_copy(
                update={"record": home_rec, "last_10": home_l10}
            ),
        }
    )


def attach_season_team_stats(
    detail: NbaGameDetail,
    pair: NbaSeasonTeamStatsPair | None,
) -> NbaGameDetail:
    """Attach season team stats from the ranks file onto a game detail payload."""
    if pair is None:
        return detail
    return detail.model_copy(update={"season_team_stats": pair})


async def _attach_season_team_stats(detail: NbaGameDetail) -> NbaGameDetail:
    """Fill the scheduled-game team block from the ranks file. No ESPN byteam."""
    if detail.status != "scheduled":
        return detail
    try:
        away_fields, home_fields = team_lines_for_game(
            "nba", detail.away.abbrev, detail.home.abbrev
        )
    except Exception as exc:
        logger.warning("NBA season ranks unavailable: %s", exc)
        return detail
    if not away_fields and not home_fields:
        return detail
    pair = NbaSeasonTeamStatsPair(
        away=NbaSeasonTeamStatLine(**away_fields),
        home=NbaSeasonTeamStatLine(**home_fields),
    )
    return attach_season_team_stats(detail, pair)


def attach_game_leaders(
    detail: NbaGameDetail,
    leaders: NbaGameLeaders | None,
) -> NbaGameDetail:
    """Attach PPG/RPG/APG game-leader cards onto a game detail payload."""
    if leaders is None:
        return detail
    return detail.model_copy(update={"game_leaders": leaders})


def _profile_identities_from_roster(
    roster: dict[str, dict],
) -> dict[str, dict[str, str | None]]:
    """ESPN id and profile headshot, keyed like ranks-file player names."""
    found: dict[str, dict[str, str | None]] = {}
    for key, entry in roster.items():
        espn_id = str(entry.get("espn_id") or "").strip()
        match_key = match_player_key(key)
        if not espn_id or not match_key or match_key in found:
            continue
        found[match_key] = {
            "player_id": espn_id,
            "headshot_url": headshot_url_for(espn_id),
        }
    return found


async def _attach_game_leaders(detail: NbaGameDetail, payload: dict) -> NbaGameDetail:
    """Leaders from the ranks file. Headshots match the player profile URL."""
    if detail.status != "scheduled":
        return detail
    try:
        picks = game_leader_picks("nba", detail.away.abbrev, detail.home.abbrev)
        identities = summary_athlete_index(payload if isinstance(payload, dict) else {})
        try:
            roster = await get_nba_player_index()
        except Exception as exc:
            logger.warning("NBA game leader roster unavailable: %s", exc)
            roster = {}
        identities.update(_profile_identities_from_roster(roster))
        leaders = cards_from_rank_picks(picks, identities)
    except Exception as exc:
        logger.warning("NBA game leaders unavailable: %s", exc)
        return detail
    return attach_game_leaders(detail, leaders)


def _one_decimal(value: float) -> str:
    return f"{value:.1f}"


def _roster_teams(roster: dict[str, dict]) -> dict[str, str]:
    teams: dict[str, str] = {}
    for key, entry in roster.items():
        abbrev = str((entry or {}).get("team_abbrev") or "").strip()
        match_key = match_player_key(key)
        if abbrev and match_key and match_key not in teams:
            teams[match_key] = abbrev
    return teams


def _injury_pairs(detail: NbaGameDetail) -> list[tuple[str, str]]:
    block = detail.injuries
    if block is None:
        return []
    rows = list(block.away) + list(block.home)
    return [(injury.name, injury.status) for injury in rows]


async def _attach_hot_streaks(detail: NbaGameDetail) -> NbaGameDetail:
    """Last-five heaters for a scheduled NBA preview. Failures stay off the page."""
    if detail.status != "scheduled":
        return detail
    logs = read_cached_logs("nba")
    status = season_logs_status("nba")
    try:
        roster = await get_nba_player_index()
    except Exception as exc:
        logger.warning("NBA hot streak roster unavailable: %s", exc)
        roster = {}
    identities = _profile_identities_from_roster(roster)
    picks = pick_hot_streaks(
        list(logs.get("player_base") or []),
        list(logs.get("team_base") or []),
        away_abbrev=detail.away.abbrev,
        home_abbrev=detail.home.abbrev,
        tip_date=_tip_date(detail.game_date),
        roster_teams=_roster_teams(roster),
        injuries=_injury_pairs(detail),
        fetched_at=status["fetched_at"],
    )
    if not picks:
        return detail
    players: list[NbaHotStreakPlayer] = []
    for pick in picks:
        identity = identities.get(pick["player_key"]) or {}
        team = detail.away if pick["side"] == "away" else detail.home
        last5 = _one_decimal(float(pick["last5_avg"]))
        season = _one_decimal(float(pick["season_avg"]))
        diff = _one_decimal(float(last5) - float(season))
        players.append(
            NbaHotStreakPlayer(
                stat=pick["stat"],
                label=pick["label"],
                player_id=identity.get("player_id"),
                player_key=pick["player_key"],
                name=pick["name"],
                team_abbrev=team.abbrev,
                side=pick["side"],
                headshot_url=identity.get("headshot_url"),
                last5_avg=last5,
                season_avg=season,
                diff=diff,
                games=[float(value) for value in pick["games"]],
            )
        )
    return detail.model_copy(update={"hot_streaks": NbaHotStreaks(players=players)})


def _hex_color(raw: str | None, fallback: str) -> str:
    s = str(raw or "").strip().lstrip("#")
    if len(s) == 6 and all(c in "0123456789abcdefABCDEF" for c in s):
        return f"#{s.upper()}"
    return fallback


def _rel_tokens(rel: object) -> set[str]:
    if isinstance(rel, list):
        return {str(x).lower() for x in rel}
    if isinstance(rel, str) and rel.strip():
        return {rel.strip().lower()}
    return set()


def _team_logo_url(logos: object, abbrev: str = "") -> str | None:
    if not isinstance(logos, list):
        return None
    entries: list[tuple[set[str], str]] = []
    for item in logos:
        if not isinstance(item, dict):
            continue
        href = str(item.get("href") or "").strip()
        if not href:
            continue
        entries.append((_rel_tokens(item.get("rel")), href))
    if not entries:
        return None
    # The 76ers dark mark is a red bell, which disappears on the red header.
    tokens = (
        ("default", "dark")
        if abbrev.strip().upper() == "PHI"
        else ("dark", "default")
    )
    for token in tokens:
        for rels, href in entries:
            if token in rels:
                return href
    return entries[0][1]


def _is_numeric_coordinate(value: object) -> bool:
    if value is None:
        return False
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


def _has_real_coordinate(coord: object) -> bool:
    return (
        isinstance(coord, dict)
        and _is_numeric_coordinate(coord.get("x"))
        and _is_numeric_coordinate(coord.get("y"))
    )


def _player_name_from_text(text: str) -> str:
    for verb in (" makes ", " misses ", " shooting ", " defensive ", " offensive "):
        if verb in text:
            return text.split(verb, 1)[0].strip()
    return text.split(" ", 2)[0] if text else ""


def _detail_status(status_block: dict) -> tuple[GameStatus, str]:
    typ = status_block.get("type") or {}
    name = str(typ.get("name") or "").upper()
    state = str(typ.get("state") or "")
    short = str(typ.get("shortDetail") or typ.get("detail") or "")

    if name in _ESPN_NON_RESULT_LABELS:
        return "scheduled", _ESPN_NON_RESULT_LABELS[name]
    if typ.get("completed") or name == "STATUS_FINAL" or state == "post":
        return "final", "Final"
    if "HALFTIME" in name or short.lower() == "halftime":
        return "halftime", "Halftime"
    if state == "in" or name == "STATUS_IN_PROGRESS":
        return "live", short or "Live"
    return "scheduled", short or "Scheduled"


_TEAM_STAT_BY_NAME = {
    "fieldgoalpct": ("field_goal_pct", "FG%"),
    "threepointfieldgoalpct": ("three_point_pct", "3P%"),
    "freethrowpct": ("free_throw_pct", "FT%"),
    "totalrebounds": ("rebounds", "Rebounds"),
    "offensiverebounds": ("offensive_rebounds", "Offensive rebounds"),
    "assists": ("assists", "Assists"),
    "steals": ("steals", "Steals"),
    "blocks": ("blocks", "Blocks"),
    "totalturnovers": ("total_turnovers", "Total turnovers"),
    "pointsinpaint": ("points_in_paint", "Points in paint"),
    "fastbreakpoints": ("fast_break_points", "Fast break points"),
    "fouls": ("fouls", "Fouls"),
}

_TEAM_STAT_BY_LABEL = {
    "field goal %": ("field_goal_pct", "FG%"),
    "three point %": ("three_point_pct", "3P%"),
    "free throw %": ("free_throw_pct", "FT%"),
    "rebounds": ("rebounds", "Rebounds"),
    "offensive rebounds": ("offensive_rebounds", "Offensive rebounds"),
    "assists": ("assists", "Assists"),
    "steals": ("steals", "Steals"),
    "blocks": ("blocks", "Blocks"),
    "total turnovers": ("total_turnovers", "Total turnovers"),
    "points in paint": ("points_in_paint", "Points in paint"),
    "fast break points": ("fast_break_points", "Fast break points"),
    "fouls": ("fouls", "Fouls"),
}


def _clamp_pct(value: int) -> int:
    return max(0, min(100, value))


def _parse_stat_int(raw: object) -> int | None:
    if raw is None or raw == "":
        return None
    try:
        return int(round(float(str(raw).replace("%", "").strip())))
    except (TypeError, ValueError):
        return None


_SHOOTING_MADE_ATT_BY_NAME = {
    "fieldgoalsmadefieldgoalsattempted": "field_goal_pct",
    "threepointfieldgoalsmadethreepointfieldgoalsattempted": "three_point_pct",
    "freethrowsmadefreethrowsattempted": "free_throw_pct",
}


def _parse_made_attempted(raw: object) -> str | None:
    text = str(raw or "").strip()
    made, separator, attempted = text.partition("-")
    if not separator or not made.isdigit() or not attempted.isdigit():
        return None
    return f"{int(made)}-{int(attempted)}"


def _shooting_display(made_attempted: str | None, pct: int) -> str | None:
    if not made_attempted:
        return None
    return f"{made_attempted}({pct}%)"


def _resolve_team_stat_key(stat: dict) -> tuple[str, str] | None:
    name_key = str(stat.get("name") or "").replace("-", "").replace("_", "").lower()
    if name_key in _TEAM_STAT_BY_NAME:
        return _TEAM_STAT_BY_NAME[name_key]
    label_key = str(stat.get("label") or "").strip().lower()
    return _TEAM_STAT_BY_LABEL.get(label_key)


def _normalize_team_stats(payload: dict) -> list[GameDetailTeamStat]:
    teams = ((payload.get("boxscore") or {}).get("teams") or [])
    by_side: dict[str, dict[str, int]] = {"away": {}, "home": {}}
    made_att: dict[str, dict[str, str]] = {"away": {}, "home": {}}
    for team in teams:
        side = str(team.get("homeAway") or "").lower()
        if side not in by_side:
            continue
        for stat in team.get("statistics") or []:
            if not isinstance(stat, dict):
                continue
            name_key = str(stat.get("name") or "").replace("-", "").replace("_", "").lower()
            shooting_key = _SHOOTING_MADE_ATT_BY_NAME.get(name_key)
            if shooting_key:
                parsed = _parse_made_attempted(stat.get("displayValue"))
                if parsed:
                    made_att[side][shooting_key] = parsed
                continue
            resolved = _resolve_team_stat_key(stat)
            if not resolved:
                continue
            key, _label = resolved
            value = _parse_stat_int(stat.get("displayValue"))
            if value is None:
                value = _parse_stat_int(stat.get("value"))
            if value is None:
                continue
            by_side[side][key] = value

    ordered: list[GameDetailTeamStat] = []
    for key, label in (
        ("field_goal_pct", "FG%"),
        ("three_point_pct", "3P%"),
        ("free_throw_pct", "FT%"),
        ("rebounds", "Rebounds"),
        ("offensive_rebounds", "Offensive rebounds"),
        ("assists", "Assists"),
        ("steals", "Steals"),
        ("blocks", "Blocks"),
        ("total_turnovers", "Total turnovers"),
        ("points_in_paint", "Points in paint"),
        ("fast_break_points", "Fast break points"),
        ("fouls", "Fouls"),
    ):
        if key not in by_side["away"] or key not in by_side["home"]:
            continue
        away_value = by_side["away"][key]
        home_value = by_side["home"][key]
        away_display = None
        home_display = None
        if key.endswith("_pct"):
            away_value = _clamp_pct(away_value)
            home_value = _clamp_pct(home_value)
            away_display = _shooting_display(made_att["away"].get(key), away_value)
            home_display = _shooting_display(made_att["home"].get(key), home_value)
        ordered.append(
            GameDetailTeamStat(
                key=key,
                label=label,
                away_value=away_value,
                home_value=home_value,
                away_display=away_display,
                home_display=home_display,
            )
        )
    return ordered


def _normalize_win_probability(payload: dict) -> GameDetailWinProbability | None:
    plays_by_id = {
        str(play.get("id")): play
        for play in (payload.get("plays") or [])
        if play.get("id") is not None
    }

    timeline: list[GameDetailWinProbabilityPoint] = []
    for index, point in enumerate(payload.get("winprobability") or []):
        if not isinstance(point, dict):
            continue
        if point.get("homeWinPercentage") is None:
            continue
        play_id = str(point.get("playId") or "")
        play = plays_by_id.get(play_id)
        if play is None:
            continue

        home_win_pct = _clamp_pct(
            int(round(float(point["homeWinPercentage"]) * 100))
        )
        period = play.get("period") or {}
        clock = play.get("clock") or {}
        team = play.get("team") or {}
        timeline.append(
            GameDetailWinProbabilityPoint(
                id=play_id or f"wp-{index}",
                period=int(period.get("number") or 0),
                clock=str(clock.get("displayValue") or ""),
                away_score=int(play.get("awayScore") or 0),
                home_score=int(play.get("homeScore") or 0),
                home_win_pct=home_win_pct,
                away_win_pct=_clamp_pct(100 - home_win_pct),
                team_id=str(team.get("id") or "") or None,
            )
        )

    team_stats = _normalize_team_stats(payload)

    if not timeline and not team_stats:
        return None

    return GameDetailWinProbability(
        summary=None,
        timeline=timeline,
        team_stats=team_stats,
    )


_LEADER_STAT_MAP = {
    "pointsPerGame": ("points", "Points"),
    "assistsPerGame": ("assists", "Assists"),
    "reboundsPerGame": ("rebounds", "Rebounds"),
}


def _normalize_matchup_prediction(payload: dict) -> GameDetailMatchupPrediction | None:
    predictor = payload.get("predictor")
    if not isinstance(predictor, dict):
        return None
    try:
        away = float((predictor.get("awayTeam") or {}).get("gameProjection"))
        home = float((predictor.get("homeTeam") or {}).get("gameProjection"))
    except (TypeError, ValueError):
        return None
    return GameDetailMatchupPrediction(
        away_win_pct=round(away),
        home_win_pct=round(home),
        source_label="ESPN game projection",
    )


def _leaders_for_team(blocks: list, team_id: str) -> list[GameDetailSeasonLeader]:
    rows: list[GameDetailSeasonLeader] = []
    for block in blocks:
        if str((block.get("team") or {}).get("id") or "") != team_id:
            continue
        for cat in block.get("leaders") or []:
            mapped = _LEADER_STAT_MAP.get(str(cat.get("name") or ""))
            if not mapped:
                continue
            stat, label = mapped
            entry = (cat.get("leaders") or [None])[0] or {}
            athlete = entry.get("athlete") or {}
            name = str(athlete.get("displayName") or "").strip()
            value = str(entry.get("displayValue") or "").strip()
            if not name or not value:
                continue
            rows.append(
                GameDetailSeasonLeader(stat=stat, label=label, name=name, value=value)
            )
    return rows


def _normalize_season_leaders(
    payload: dict, *, away_id: str, home_id: str
) -> GameDetailSeasonLeaders | None:
    blocks = payload.get("leaders")
    if not isinstance(blocks, list) or not blocks:
        return None
    away = _leaders_for_team(blocks, away_id)
    home = _leaders_for_team(blocks, home_id)
    if not away and not home:
        return None
    return GameDetailSeasonLeaders(away=away, home=home)


def _injuries_for_team(blocks: list, team_id: str) -> list[GameDetailInjury]:
    rows: list[GameDetailInjury] = []
    for block in blocks:
        if str((block.get("team") or {}).get("id") or "") != team_id:
            continue
        for item in block.get("injuries") or []:
            athlete = item.get("athlete") or {}
            name = str(athlete.get("displayName") or "").strip()
            if not name:
                continue
            pos = athlete.get("position") or {}
            position = str(pos.get("abbreviation") or "").strip() or None
            details = item.get("details") or {}
            detail = str(details.get("type") or "").strip() or None
            status = str(item.get("status") or "").strip() or "Unknown"
            rows.append(
                GameDetailInjury(
                    name=name, position=position, status=status, detail=detail
                )
            )
    return rows


def _normalize_injuries(
    payload: dict, *, away_id: str, home_id: str
) -> GameDetailInjuries | None:
    blocks = payload.get("injuries")
    if not isinstance(blocks, list):
        return None
    away = _injuries_for_team(blocks, away_id)
    home = _injuries_for_team(blocks, home_id)
    if not away and not home:
        return None
    return GameDetailInjuries(away=away, home=home)


def _competitor_team_ids(payload: dict) -> tuple[str, str]:
    comp = ((payload.get("header") or {}).get("competitions") or [{}])[0]
    teams = {c.get("homeAway"): c for c in (comp.get("competitors") or [])}
    away_c, home_c = teams.get("away") or {}, teams.get("home") or {}
    away_id = str((away_c.get("team") or {}).get("id") or "")
    home_id = str((home_c.get("team") or {}).get("id") or "")
    return away_id, home_id


def _prior_event_ids_by_team(payload: dict) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for block in payload.get("lastFiveGames") or []:
        team_id = str((block.get("team") or {}).get("id") or "")
        events = block.get("events") or []
        if not team_id or not events:
            continue
        event_id = str(events[0].get("id") or "").strip()
        if event_id:
            mapping[team_id] = event_id
    return mapping


async def _fetch_prior_game_summaries(
    payload: dict, *, away_id: str, home_id: str
) -> dict[str, dict] | None:
    prior_ids = _prior_event_ids_by_team(payload)
    away_event = prior_ids.get(away_id)
    home_event = prior_ids.get(home_id)
    if not away_event or not home_event:
        return None
    try:
        away_summary, home_summary = await asyncio.gather(
            fetch_espn_summary(away_event),
            fetch_espn_summary(home_event),
        )
    except Exception:
        return None
    return {away_id: away_summary, home_id: home_summary}


def _competitor_abbrevs(payload: dict) -> tuple[str, str]:
    comp = ((payload.get("header") or {}).get("competitions") or [{}])[0]
    teams = {c.get("homeAway"): c for c in (comp.get("competitors") or [])}
    away_c, home_c = teams.get("away") or {}, teams.get("home") or {}
    away_abbr = str((away_c.get("team") or {}).get("abbreviation") or "")
    home_abbr = str((home_c.get("team") or {}).get("abbreviation") or "")
    return away_abbr, home_abbr


async def _safe_roster_index(team_id: str) -> dict[str, dict[str, str | None]]:
    try:
        return await get_roster_index(team_id)
    except Exception:
        return {}


async def _projected_starters_from_rotowire(
    payload: dict, *, away_id: str, home_id: str
) -> GameDetailProjectedStarters | None:
    away_abbr, home_abbr = _competitor_abbrevs(payload)
    if not away_abbr or not home_abbr:
        return None
    try:
        rw = await get_rotowire_starters_for_matchup(
            away_abbr=away_abbr, home_abbr=home_abbr
        )
    except Exception:
        logger.warning(
            "Rotowire projected starters fetch failed for %s @ %s",
            away_abbr,
            home_abbr,
            exc_info=True,
        )
        return None
    if rw is None:
        return None
    away_idx, home_idx = await asyncio.gather(
        _safe_roster_index(away_id),
        _safe_roster_index(home_id),
    )
    return GameDetailProjectedStarters(
        note="RotoWire expected lineup",
        away=_to_game_detail_starters(enrich_starters(rw["away"], away_idx)),
        home=_to_game_detail_starters(enrich_starters(rw["home"], home_idx)),
    )


def _to_game_detail_starters(starters: list[RosterStarter]) -> list[GameDetailStarter]:
    """Map the provider's lean starter shape onto the domain response schema."""
    return [
        GameDetailStarter(
            jersey=s.jersey, name=s.name, position=s.position, gtd=s.gtd
        )
        for s in starters
    ]


def _starters_from_summary(summary: dict, *, team_id: str) -> list[GameDetailStarter] | None:
    players = (summary.get("boxscore") or {}).get("players")
    if not isinstance(players, list):
        return None
    for block in players:
        if str((block.get("team") or {}).get("id") or "") != team_id:
            continue
        stats = block.get("statistics") or []
        if not stats:
            return None
        athletes = stats[0].get("athletes") or []
        starters: list[GameDetailStarter] = []
        for row in athletes:
            if not row.get("starter"):
                continue
            athlete = row.get("athlete") or {}
            name = str(athlete.get("displayName") or "").strip()
            if not name:
                continue
            jersey = athlete.get("jersey")
            jersey_s = (
                str(jersey).strip()
                if jersey is not None and str(jersey).strip()
                else None
            )
            pos = athlete.get("position") or {}
            position = str(pos.get("abbreviation") or "").strip() or None
            starters.append(
                GameDetailStarter(
                    jersey=jersey_s, name=name, position=position, gtd=False
                )
            )
            if len(starters) == 5:
                break
        return starters if len(starters) == 5 else None
    return None


_BOX_SCORE_COLUMNS = [
    "MIN",
    "PTS",
    "REB",
    "OREB",
    "DREB",
    "AST",
    "STL",
    "BLK",
    "+/-",
    "TOV",
    "PF",
    "FG",
    "3P",
    "FT",
    "TS%",
]
_BOX_SCORE_SOURCE = {
    "TOV": ("TOV", "TO"),
    "3P": ("3P", "3PT"),
}


def _stat_at(raw: list, label_index: dict[str, int], column: str) -> str:
    for label in _BOX_SCORE_SOURCE.get(column, (column,)):
        index = label_index.get(label)
        if index is not None and index < len(raw):
            return str(raw[index])
    return ""


def _made_attempts(value: str) -> tuple[float, float] | None:
    if "-" not in value:
        return None
    made_s, att_s = value.split("-", 1)
    try:
        return float(made_s), float(att_s)
    except ValueError:
        return None


def _true_shooting(pts: str, fg: str, ft: str) -> str:
    try:
        points = float(pts)
    except ValueError:
        return ""
    fg_pair = _made_attempts(fg)
    ft_pair = _made_attempts(ft)
    if fg_pair is None or ft_pair is None:
        return ""
    _, fga = fg_pair
    _, fta = ft_pair
    denom = 2 * (fga + 0.44 * fta)
    if denom <= 0:
        return ""
    return f"{(points / denom) * 100:.1f}"


def _column_values(
    raw: list, label_index: dict[str, int], *, blank: bool
) -> list[str]:
    if blank:
        return [""] * len(_BOX_SCORE_COLUMNS)
    mapped = {
        column: _stat_at(raw, label_index, column)
        for column in _BOX_SCORE_COLUMNS
        if column != "TS%"
    }
    return [
        mapped[column] if column != "TS%" else _true_shooting(mapped["PTS"], mapped["FG"], mapped["FT"])
        for column in _BOX_SCORE_COLUMNS
    ]


def _players_from_boxscore_block(
    block: dict,
) -> tuple[list[GameDetailBoxScorePlayer], list[str] | None]:
    stats_groups = block.get("statistics") or []
    if not stats_groups:
        return [], None
    group = stats_groups[0] if isinstance(stats_groups[0], dict) else {}
    labels = [str(label) for label in (group.get("labels") or group.get("names") or [])]
    label_index = {label: index for index, label in enumerate(labels)}
    athletes = group.get("athletes") or []
    players: list[GameDetailBoxScorePlayer] = []
    for row in athletes:
        if not isinstance(row, dict):
            continue
        athlete = row.get("athlete") or {}
        name = str(athlete.get("displayName") or "").strip()
        if not name:
            continue
        did_not_play = bool(row.get("didNotPlay"))
        reason = str(row.get("reason") or "").strip() or None
        athlete_id = str(athlete.get("id") or "").strip() or None
        players.append(
            GameDetailBoxScorePlayer(
                name=name,
                did_not_play=did_not_play,
                values=_column_values(
                    list(row.get("stats") or []),
                    label_index,
                    blank=did_not_play,
                ),
                espn_athlete_id=athlete_id,
                starter=bool(row.get("starter")),
                dnp_reason=reason if did_not_play else None,
                player_key=match_player_key(name),
            )
        )
    totals_raw = group.get("totals")
    totals = (
        _column_values(list(totals_raw), label_index, blank=False)
        if isinstance(totals_raw, list) and totals_raw
        else None
    )
    return players, totals


def _normalize_box_score(
    payload: dict, *, away_id: str, home_id: str
) -> GameDetailBoxScore | None:
    blocks = ((payload.get("boxscore") or {}).get("players") or [])
    if not isinstance(blocks, list) or not blocks:
        return None

    by_team: dict[str, tuple[list[GameDetailBoxScorePlayer], list[str] | None]] = {}
    for block in blocks:
        if not isinstance(block, dict):
            continue
        team_id = str((block.get("team") or {}).get("id") or "")
        if not team_id:
            continue
        players, totals = _players_from_boxscore_block(block)
        if players:
            by_team[team_id] = (players, totals)

    away, away_totals = by_team.get(away_id, ([], None))
    home, home_totals = by_team.get(home_id, ([], None))
    if not away and not home:
        return None

    return GameDetailBoxScore(
        columns=list(_BOX_SCORE_COLUMNS),
        away=away,
        home=home,
        away_totals=away_totals,
        home_totals=home_totals,
    )


def _period_label(period: int) -> str:
    if period <= 4:
        return str(period)
    overtime = period - 4
    return "OT" if overtime == 1 else f"{overtime}OT"


def _line_value(entry: object) -> int | None:
    if not isinstance(entry, dict):
        return None
    raw = entry.get("value")
    if raw is None or raw == "":
        raw = entry.get("displayValue")
    if raw is None or raw == "":
        return None
    try:
        return int(float(raw))
    except (TypeError, ValueError):
        return None


def _normalize_line_score(comp: dict) -> GameDetailLineScore | None:
    competitors = comp.get("competitors") or []
    if not isinstance(competitors, list):
        return None
    sides: dict[str, list[int | None]] = {}
    for competitor in competitors:
        if not isinstance(competitor, dict):
            continue
        side = str(competitor.get("homeAway") or "")
        raw_scores = competitor.get("linescores")
        if side not in ("away", "home") or not isinstance(raw_scores, list) or not raw_scores:
            continue
        sides[side] = [_line_value(item) for item in raw_scores]
    if "away" not in sides and "home" not in sides:
        return None
    length = max(len(sides.get("away") or []), len(sides.get("home") or []))

    def padded(side: str) -> list[int | None]:
        values = list(sides.get(side) or [])
        return values + [None] * (length - len(values))

    return GameDetailLineScore(
        periods=[_period_label(period) for period in range(1, length + 1)],
        away=padded("away"),
        home=padded("home"),
    )


def _competition_game_date(comp: dict) -> str | None:
    raw = comp.get("date")
    if not isinstance(raw, str) or len(raw) < 10:
        return None
    candidate = raw[:10]
    try:
        date.fromisoformat(candidate)
    except ValueError:
        return None
    return candidate


def _kickoff(comp: dict) -> str | None:
    raw = comp.get("date")
    if not isinstance(raw, str):
        return None
    value = raw.strip()
    return value or None


def _optional_hex_color(raw: str | None) -> str | None:
    parsed = _hex_color(raw, "")
    return parsed or None


def _pick_broadcast(comp: dict) -> str | None:
    broadcasts = comp.get("broadcasts") or []
    if not isinstance(broadcasts, list):
        return None

    def short_name(entry: dict) -> str | None:
        media = entry.get("media") or {}
        name = media.get("shortName") if isinstance(media, dict) else None
        return str(name).strip() or None if name else None

    nationals = [
        b for b in broadcasts
        if isinstance(b, dict)
        and (
            b.get("isNational") is True
            or str((b.get("market") or {}).get("type") or "").lower() == "national"
        )
    ]
    pool = nationals or [b for b in broadcasts if isinstance(b, dict)]

    def is_tv(entry: dict) -> bool:
        t = entry.get("type") or {}
        return str((t.get("shortName") if isinstance(t, dict) else "") or "").lower() == "tv"

    for entry in pool:
        if is_tv(entry):
            name = short_name(entry)
            if name:
                return name
    for entry in pool:
        name = short_name(entry)
        if name:
            return name
    return None


def _venue_city_state(game_info: dict) -> tuple[str | None, str | None]:
    venue = game_info.get("venue") or {}
    if not isinstance(venue, dict):
        return None, None
    address = venue.get("address") or {}
    if not isinstance(address, dict):
        return None, None
    city = str(address.get("city") or "").strip() or None
    state = str(address.get("state") or "").strip() or None
    return city, state


def _normalize_officials(game_info: dict) -> list[GameDetailOfficial] | None:
    raw = game_info.get("officials") or []
    if not isinstance(raw, list) or not raw:
        return None
    out: list[GameDetailOfficial] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("displayName") or entry.get("fullName") or "").strip()
        if not name:
            continue
        try:
            order = int(entry.get("order") or 0)
        except (TypeError, ValueError):
            order = 0
        out.append(GameDetailOfficial(name=name, order=order))
    if not out:
        return None
    out.sort(key=lambda o: o.order)
    return out


def _normalize_projected_starters(
    *,
    status: GameStatus,
    away_id: str,
    home_id: str,
    prior_game_summaries: dict[str, dict] | None,
) -> GameDetailProjectedStarters | None:
    if status != "scheduled" or not prior_game_summaries:
        return None
    away_summary = prior_game_summaries.get(away_id)
    home_summary = prior_game_summaries.get(home_id)
    if not away_summary or not home_summary:
        return None
    away = _starters_from_summary(away_summary, team_id=away_id)
    home = _starters_from_summary(home_summary, team_id=home_id)
    if away is None or home is None:
        return None
    return GameDetailProjectedStarters(
        note="from each team's last game",
        away=away,
        home=home,
    )


def normalize_espn_summary(
    payload: dict,
    *,
    espn_event_id: str,
    fetched_at: str,
    prior_game_summaries: dict[str, dict] | None = None,
    projected_starters: GameDetailProjectedStarters | None = None,
) -> NbaGameDetail:
    header = payload.get("header") or {}
    comp = (header.get("competitions") or [{}])[0]
    status_block = comp.get("status") or {}
    teams = {c.get("homeAway"): c for c in (comp.get("competitors") or [])}
    away_c, home_c = teams.get("away") or {}, teams.get("home") or {}
    game_info = payload.get("gameInfo") or {}
    if not isinstance(game_info, dict):
        game_info = {}
    venue = (game_info.get("venue") or {}).get("fullName")
    venue_city, venue_state = _venue_city_state(game_info)
    status, status_label = _detail_status(status_block)

    def team(c: dict, fallback_color: str) -> GameDetailTeam:
        t = c.get("team") or {}
        raw = c.get("score")
        score = int(raw) if raw not in (None, "") else None
        abbrev = str(t.get("abbreviation") or "")
        # Prefer official primary palette over ESPN secondary accents.
        color = palette_team_color(abbrev) or _hex_color(
            t.get("color"), fallback_color
        )
        return GameDetailTeam(
            id=str(t.get("id") or ""),
            abbrev=abbrev,
            name=str(t.get("displayName") or ""),
            score=score if status != "scheduled" else None,
            color=color,
            alternate_color=_optional_hex_color(t.get("alternateColor")),
            logo_url=_team_logo_url(t.get("logos"), abbrev),
        )

    raw_plays = payload.get("plays") or []
    plays: list[GameDetailPlay] = []
    shots: list[GameDetailShot] = []
    for p in raw_plays:
        period = int((p.get("period") or {}).get("number") or 0)
        clock = str((p.get("clock") or {}).get("displayValue") or "")
        team_id = str((p.get("team") or {}).get("id") or "") or None
        text = str(p.get("text") or "")
        shooting = bool(p.get("shootingPlay"))
        scoring = bool(p.get("scoringPlay"))
        play = GameDetailPlay(
            id=str(p.get("id") or ""),
            team_id=team_id,
            period=period,
            clock=clock,
            text=text,
            scoring=scoring,
            away_score=int(p.get("awayScore") or 0),
            home_score=int(p.get("homeScore") or 0),
            shooting=shooting,
        )
        plays.append(play)

        is_free_throw = "free throw" in text.lower()
        coord = p.get("coordinate")
        if shooting and not is_free_throw and _has_real_coordinate(coord):
            shots.append(
                GameDetailShot(
                    id=play.id,
                    team_id=team_id or "",
                    player_name=_player_name_from_text(text),
                    made=scoring,
                    x=float(coord["x"]),
                    y=float(coord["y"]),
                    period=period,
                    clock=clock,
                )
            )

    display_clock = str(status_block.get("displayClock") or "").strip()
    current_period = status_block.get("period")
    latest_src = None
    if raw_plays and display_clock:
        for p in raw_plays:
            p_clock = str((p.get("clock") or {}).get("displayValue") or "")
            p_period = int((p.get("period") or {}).get("number") or 0)
            if p_clock == display_clock and p_period == current_period:
                latest_src = p
                break
    if latest_src is None and raw_plays:
        latest_src = raw_plays[-1]
    latest = None
    if latest_src is not None:
        latest = GameDetailLatestPlay(
            id=str(latest_src.get("id") or ""),
            clock=str((latest_src.get("clock") or {}).get("displayValue") or ""),
            period=int((latest_src.get("period") or {}).get("number") or 0),
            text=str(latest_src.get("text") or ""),
            team_id=str((latest_src.get("team") or {}).get("id") or "") or None,
        )

    win_probability = _normalize_win_probability(payload)

    away_id = str((away_c.get("team") or {}).get("id") or "")
    home_id = str((home_c.get("team") or {}).get("id") or "")
    matchup_prediction = _normalize_matchup_prediction(payload)
    season_leaders = _normalize_season_leaders(
        payload, away_id=away_id, home_id=home_id
    )
    injuries = _normalize_injuries(payload, away_id=away_id, home_id=home_id)
    if projected_starters is not None:
        resolved_projected_starters = projected_starters
    else:
        resolved_projected_starters = _normalize_projected_starters(
            status=status,
            away_id=away_id,
            home_id=home_id,
            prior_game_summaries=prior_game_summaries,
        )
    box_score = _normalize_box_score(payload, away_id=away_id, home_id=home_id)
    line_score = _normalize_line_score(comp if isinstance(comp, dict) else {})

    return NbaGameDetail(
        espn_event_id=espn_event_id,
        status=status,
        status_label=status_label,
        venue=str(venue) if venue else None,
        game_date=_competition_game_date(comp if isinstance(comp, dict) else {}),
        kickoff=_kickoff(comp if isinstance(comp, dict) else {}),
        broadcast=_pick_broadcast(comp if isinstance(comp, dict) else {}),
        venue_city=venue_city,
        venue_state=venue_state,
        officials=_normalize_officials(game_info),
        away=team(away_c, FALLBACK_AWAY_COLOR),
        home=team(home_c, FALLBACK_HOME_COLOR),
        fg_made=sum(1 for s in shots if s.made),
        fg_attempted=len(shots),
        latest_play=latest,
        shots=shots,
        plays=list(reversed(plays)),
        win_probability=win_probability,
        matchup_prediction=matchup_prediction,
        projected_starters=resolved_projected_starters,
        season_leaders=season_leaders,
        injuries=injuries,
        line_score=line_score,
        box_score=box_score,
        fetched_at=fetched_at,
    )
