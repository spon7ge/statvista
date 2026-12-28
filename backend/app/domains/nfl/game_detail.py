from __future__ import annotations

import asyncio
import logging
import re
import time
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from app.domains.betting.nfl_log_cache import load_nfl_table
from app.domains.betting.player_match_keys import match_player_key
from app.domains.nfl.hot_streaks import pick_hot_streaks
from app.domains.nfl.schemas_game_detail import (
    NflGameDetail,
    NflGameDetailBoxAthlete,
    NflGameDetailBoxGroup,
    NflGameDetailBoxScore,
    NflGameDetailDrive,
    NflGameDetailInjuries,
    NflGameDetailInjury,
    NflGameDetailLineScore,
    NflGameDetailMatchupPrediction,
    NflGameDetailOfficial,
    NflGameDetailProjectedStarters,
    NflGameDetailScoringPlay,
    NflGameDetailSituation,
    NflGameDetailStarter,
    NflGameDetailTeam,
    NflGameDetailTeamStat,
    NflGameDetailWinProbability,
    NflGameDetailWinProbabilityPoint,
    NflGameLeaderCard,
    NflGameLeaders,
    NflHotStreakPlayer,
    NflHotStreaks,
    NflSeasonTeamStatLine,
    NflSeasonTeamStatsPair,
)
from app.domains.nfl.scoreboard import _espn_status, _espn_team_record

logger = logging.getLogger(__name__)

ESPN_SUMMARY_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary"
)
ESPN_DEPTH_CHART_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/{team_id}/depthcharts"
)
ESPN_TIMEOUT_SECONDS = 8.0
FALLBACK_AWAY_COLOR = "#7C3AED"
FALLBACK_HOME_COLOR = "#EA580C"
ET = ZoneInfo("America/New_York")
_EVENT_ID_PATTERN = re.compile(r"^\d{6,12}$")
_NOT_FOUND_CACHE_TTL_SECONDS = 45
_cache: dict[str, dict] = {}
_DEAD_BALL_TYPES = {"kickoff", "punt"}
_BOX_GROUPS = ("passing", "rushing", "receiving")
_GAME_LEADER_KEYS = (
    ("passingYards", "pass_yds", "PASS"),
    ("rushingYards", "rush_yds", "RUSH"),
    ("receivingYards", "rec_yds", "REC"),
)
_OFFENSE_STARTER_SLOTS = (
    ("qb", "QB"),
    ("rb", "RB"),
    ("wr1", "WR"),
    ("wr2", "WR"),
    ("wr3", "WR"),
    ("te", "TE"),
    ("lt", "LT"),
    ("lg", "LG"),
    ("c", "C"),
    ("rg", "RG"),
    ("rt", "RT"),
)
_SEASON_TEAM_STATS = (
    ("totalPointsPerGame", "pts"),
    ("yardsPerGame", "ypg"),
    ("passingYardsPerGame", "pass_ypg"),
    ("rushingYardsPerGame", "rush_ypg"),
    ("totalPointsPerGameAllowed", "pts_allowed"),
    ("yardsPerGameAllowed", "ypg_allowed"),
    ("passingYardsPerGameAllowed", "pass_ypg_allowed"),
    ("rushingYardsPerGameAllowed", "rush_ypg_allowed"),
)
_YARDS_RE = re.compile(r"([\d,]+)\s*YDS", re.IGNORECASE)
_GENERATION_SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "v"}
_TEAM_STATS = (
    ("totalYards", "Total yards", "total_yards"),
    ("netPassingYards", "Passing yards", "passing"),
    ("rushingYards", "Rushing yards", "rushing"),
    ("firstDowns", "First downs", "first_downs"),
    ("thirdDownEff", "3rd down", "third_down"),
    ("turnovers", "Turnovers", "turnovers"),
    ("totalPenaltiesYards", "Penalties", "penalties"),
    ("possessionTime", "Time of poss.", "possession"),
)


def is_valid_espn_event_id(espn_event_id: str) -> bool:
    return bool(_EVENT_ID_PATTERN.match(espn_event_id))


def clear_game_detail_cache() -> None:
    _cache.clear()


def _cache_not_found(espn_event_id: str, *, now: float) -> None:
    _cache[espn_event_id] = {
        "not_found": True,
        "expires_at": now + _NOT_FOUND_CACHE_TTL_SECONDS,
    }


def cache_ttl_seconds(detail: NflGameDetail) -> int:
    if detail.status in ("live", "halftime"):
        return 15
    return 60


async def fetch_espn_summary(espn_event_id: str) -> dict:
    async with httpx.AsyncClient(timeout=ESPN_TIMEOUT_SECONDS) as client:
        response = await client.get(
            ESPN_SUMMARY_URL, params={"event": espn_event_id}
        )
        response.raise_for_status()
        return response.json()


async def fetch_espn_depth_chart(team_id: str) -> dict:
    async with httpx.AsyncClient(timeout=ESPN_TIMEOUT_SECONDS) as client:
        response = await client.get(
            ESPN_DEPTH_CHART_URL.format(team_id=team_id)
        )
        response.raise_for_status()
        payload = response.json()
        return payload if isinstance(payload, dict) else {}


def _is_not_found_payload(payload: dict) -> bool:
    try:
        comp = _header_competition(payload)
        _competitors(comp)
    except LookupError:
        return True
    return False


async def get_game_detail(espn_event_id: str) -> NflGameDetail:
    now = time.time()
    cached = _cache.get(espn_event_id)
    if cached and cached["expires_at"] > now:
        if cached.get("not_found"):
            raise LookupError(espn_event_id)
        return cached["response"]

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

    fetched_at = datetime.now(ET).isoformat()
    detail = normalize_espn_summary(
        payload,
        espn_event_id=espn_event_id,
        fetched_at=fetched_at,
    )
    if detail.status == "scheduled":
        detail = await _attach_projected_starters(detail)
        try:
            detail = await _attach_hot_streaks(detail)
        except Exception as exc:
            logger.warning(
                "NFL hot streaks unavailable for game %s: %s",
                espn_event_id,
                exc,
            )
    _cache[espn_event_id] = {
        "response": detail,
        "expires_at": now + cache_ttl_seconds(detail),
    }
    return detail


def _header_competition(payload: dict) -> dict:
    header = payload.get("header")
    if not isinstance(header, dict):
        raise LookupError("Game not found")
    competitions = header.get("competitions")
    if not isinstance(competitions, list) or not competitions:
        raise LookupError("Game not found")
    comp = competitions[0]
    if not isinstance(comp, dict):
        raise LookupError("Game not found")
    return comp


def _competitors(comp: dict) -> tuple[dict, dict]:
    by_side = {
        str(row.get("homeAway") or ""): row
        for row in (comp.get("competitors") or [])
        if isinstance(row, dict)
    }
    away = by_side.get("away")
    home = by_side.get("home")
    if not isinstance(away, dict) or not isinstance(home, dict):
        raise LookupError("Game not found")
    return away, home


def _color(raw: object, fallback: str) -> str:
    text = str(raw or "").strip()
    if not text:
        return fallback
    return text if text.startswith("#") else f"#{text}"


def _logo_url(team: dict) -> str | None:
    logos = team.get("logos")
    if isinstance(logos, list):
        ranked: list[tuple[int, str]] = []
        for item in logos:
            if not isinstance(item, dict):
                continue
            href = str(item.get("href") or "").strip()
            if not href:
                continue
            rel = {str(token).lower() for token in (item.get("rel") or [])}
            rank = 0 if "dark" in rel else 1 if "default" in rel else 2
            ranked.append((rank, href))
        if ranked:
            ranked.sort(key=lambda row: row[0])
            return ranked[0][1]
    logo = str(team.get("logo") or "").strip()
    return logo or None


def _score(raw: object) -> int | None:
    if raw in (None, ""):
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _team(
    competitor: dict,
    fallback: str,
    *,
    last_5: str | None = None,
) -> NflGameDetailTeam:
    team = competitor.get("team") or {}
    alternate_raw = team.get("alternateColor") if isinstance(team, dict) else None
    return NflGameDetailTeam(
        id=str(team.get("id") or ""),
        abbrev=str(team.get("abbreviation") or "").strip().upper(),
        name=str(team.get("displayName") or team.get("name") or ""),
        score=_score(competitor.get("score")),
        color=_color(team.get("color"), fallback),
        alternate_color=(
            _color(alternate_raw, "")
            if str(alternate_raw or "").strip()
            else None
        ),
        logo_url=_logo_url(team if isinstance(team, dict) else {}),
        record=_espn_team_record(competitor),
        last_5=last_5,
    )


def _period_label(period: int) -> str:
    if period <= 4:
        return str(period)
    overtime = period - 4
    return "OT" if overtime == 1 else f"{overtime}OT"


def _line_value(item: object) -> int | None:
    if isinstance(item, dict):
        raw = item.get("displayValue", item.get("value"))
    else:
        raw = item
    if raw in (None, ""):
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _line_score(comp: dict) -> NflGameDetailLineScore | None:
    sides: dict[str, list[int | None]] = {}
    for competitor in comp.get("competitors") or []:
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

    return NflGameDetailLineScore(
        periods=[_period_label(period) for period in range(1, length + 1)],
        away=padded("away"),
        home=padded("home"),
    )


def _game_date(comp: dict) -> str | None:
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


def _broadcast(comp: dict) -> str | None:
    names: list[str] = []
    for entry in comp.get("broadcasts") or []:
        if not isinstance(entry, dict):
            continue
        media = entry.get("media") or {}
        name = str((media.get("shortName") if isinstance(media, dict) else "") or "").strip()
        if name and name not in names:
            names.append(name)
    return " / ".join(names) if names else None


def _venue(game_info: dict) -> tuple[str | None, str | None, str | None]:
    venue = game_info.get("venue") or {}
    if not isinstance(venue, dict):
        return None, None, None
    name = str(venue.get("fullName") or venue.get("name") or "").strip() or None
    address = venue.get("address") or {}
    city = state = None
    if isinstance(address, dict):
        city = str(address.get("city") or "").strip() or None
        state = str(address.get("state") or "").strip() or None
    return name, city, state


def _officials(game_info: dict) -> list[NflGameDetailOfficial] | None:
    raw = game_info.get("officials") or []
    if not isinstance(raw, list) or not raw:
        return None
    out: list[NflGameDetailOfficial] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("displayName") or entry.get("fullName") or "").strip()
        if not name:
            continue
        position_block = entry.get("position") or {}
        position = None
        if isinstance(position_block, dict):
            position = str(
                position_block.get("displayName") or position_block.get("name") or ""
            ).strip() or None
        try:
            order = int(entry.get("order") or 0)
        except (TypeError, ValueError):
            order = 0
        out.append(NflGameDetailOfficial(name=name, order=order, position=position))
    if not out:
        return None
    out.sort(key=lambda official: (0 if official.position == "Referee" else 1, official.order))
    return out


def _all_drives(payload: dict) -> list[tuple[dict, bool]]:
    drives = payload.get("drives") or {}
    if not isinstance(drives, dict):
        return []
    rows: list[tuple[dict, bool]] = []
    for drive in drives.get("previous") or []:
        if isinstance(drive, dict):
            rows.append((drive, False))
    current = drives.get("current")
    if isinstance(current, dict):
        current_id = str(current.get("id") or "")
        if not any(str(drive.get("id") or "") == current_id for drive, _ in rows):
            rows.append((current, True))
        else:
            rows = [
                (drive, str(drive.get("id") or "") == current_id) for drive, _ in rows
            ]
            if not any(is_current for _, is_current in rows):
                rows.append((current, True))
    return rows


def _plays_from_drives(payload: dict) -> list[dict]:
    plays: list[dict] = []
    for drive, _ in _all_drives(payload):
        for play in drive.get("plays") or []:
            if isinstance(play, dict):
                plays.append(play)
    return plays


def _latest_play(payload: dict) -> dict | None:
    drives = payload.get("drives") or {}
    current = drives.get("current") if isinstance(drives, dict) else None
    if isinstance(current, dict):
        plays = [play for play in (current.get("plays") or []) if isinstance(play, dict)]
        if plays:
            return plays[-1]
    plays = _plays_from_drives(payload)
    return plays[-1] if plays else None


def _play_type_name(play: dict) -> str:
    typ = play.get("type") or {}
    if isinstance(typ, dict):
        return str(typ.get("text") or typ.get("abbreviation") or "").strip().lower()
    return str(typ or "").strip().lower()


def _int_or_none(raw: object) -> int | None:
    if raw in (None, ""):
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _situation(payload: dict) -> tuple[NflGameDetailSituation | None, str | None]:
    play = _latest_play(payload)
    if play is None:
        return None, None
    last_play_text = str(play.get("text") or "").strip() or None
    if _play_type_name(play) in _DEAD_BALL_TYPES:
        return None, last_play_text
    end = play.get("end") or {}
    if not isinstance(end, dict):
        return None, last_play_text
    down = _int_or_none(end.get("down"))
    if down is None or down < 1:
        return None, last_play_text
    team = end.get("team") or {}
    possession = str(team.get("id") or "").strip() or None if isinstance(team, dict) else None
    return (
        NflGameDetailSituation(
            possession_team_id=possession,
            down=down,
            distance=_int_or_none(end.get("distance")),
            yard_line=_int_or_none(end.get("yardLine")),
            yards_to_endzone=_int_or_none(end.get("yardsToEndzone")),
            down_distance_text=str(end.get("downDistanceText") or "").strip() or None,
            possession_text=str(end.get("possessionText") or "").strip() or None,
            last_play_text=last_play_text,
        ),
        last_play_text,
    )


def _scoring_plays(payload: dict) -> list[NflGameDetailScoringPlay]:
    out: list[NflGameDetailScoringPlay] = []
    for play in payload.get("scoringPlays") or []:
        if not isinstance(play, dict):
            continue
        period = play.get("period") or {}
        clock = play.get("clock") or {}
        team = play.get("team") or {}
        out.append(
            NflGameDetailScoringPlay(
                id=str(play.get("id") or ""),
                team_id=str(team.get("id") or "").strip() or None
                if isinstance(team, dict)
                else None,
                text=str(play.get("text") or "").strip(),
                period=int((period.get("number") if isinstance(period, dict) else 0) or 0),
                clock=str(
                    (clock.get("displayValue") if isinstance(clock, dict) else clock) or ""
                ),
                away_score=int(play.get("awayScore") or 0),
                home_score=int(play.get("homeScore") or 0),
            )
        )
    return out


def _drives(payload: dict) -> list[NflGameDetailDrive]:
    out: list[NflGameDetailDrive] = []
    for drive, is_current in _all_drives(payload):
        team = drive.get("team") or {}
        result = str(drive.get("displayResult") or drive.get("result") or "").strip()
        if is_current and not result:
            result = "In progress"
        elapsed = drive.get("timeElapsed") or {}
        out.append(
            NflGameDetailDrive(
                id=str(drive.get("id") or ""),
                team_id=str(team.get("id") or "").strip() or None
                if isinstance(team, dict)
                else None,
                description=str(drive.get("description") or "").strip(),
                result=result or "In progress",
                yards=_int_or_none(drive.get("yards")),
                plays=_int_or_none(drive.get("offensivePlays")),
                time_elapsed=str(
                    (elapsed.get("displayValue") if isinstance(elapsed, dict) else elapsed)
                    or ""
                ).strip()
                or None,
                is_score=bool(drive.get("isScore")),
                is_current=is_current,
            )
        )
    return out


def _clamp_pct(value: int) -> int:
    return max(0, min(100, value))


def _win_probability(payload: dict) -> NflGameDetailWinProbability | None:
    plays_by_id = {
        str(play.get("id")): play
        for play in _plays_from_drives(payload)
        if play.get("id") is not None
    }
    timeline: list[NflGameDetailWinProbabilityPoint] = []
    for index, point in enumerate(payload.get("winprobability") or []):
        if not isinstance(point, dict) or point.get("homeWinPercentage") is None:
            continue
        play_id = str(point.get("playId") or "")
        play = plays_by_id.get(play_id) or {}
        home_win_pct = _clamp_pct(int(round(float(point["homeWinPercentage"]) * 100)))
        period = play.get("period") or {}
        clock = play.get("clock") or {}
        end = play.get("end") or {}
        team = end.get("team") if isinstance(end, dict) else {}
        timeline.append(
            NflGameDetailWinProbabilityPoint(
                id=play_id or f"wp-{index}",
                period=int((period.get("number") if isinstance(period, dict) else 0) or 0),
                clock=str(
                    (clock.get("displayValue") if isinstance(clock, dict) else clock) or ""
                ),
                away_score=int(play.get("awayScore") or 0),
                home_score=int(play.get("homeScore") or 0),
                home_win_pct=home_win_pct,
                away_win_pct=_clamp_pct(100 - home_win_pct),
                team_id=str((team or {}).get("id") or "").strip() or None
                if isinstance(team, dict)
                else None,
            )
        )
    if not timeline:
        return None
    return NflGameDetailWinProbability(
        home_win_pct=timeline[-1].home_win_pct,
        timeline=timeline,
    )


def _headshot(athlete: dict) -> str | None:
    raw = athlete.get("headshot")
    if isinstance(raw, dict):
        href = str(raw.get("href") or "").strip()
        return href or None
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    athlete_id = str(athlete.get("id") or "").strip()
    if athlete_id:
        return f"https://a.espncdn.com/i/headshots/nfl/players/full/{athlete_id}.png"
    return None


def _box_groups(block: dict) -> list[NflGameDetailBoxGroup]:
    groups: list[NflGameDetailBoxGroup] = []
    by_name = {
        str(group.get("name") or ""): group
        for group in (block.get("statistics") or [])
        if isinstance(group, dict)
    }
    for name in _BOX_GROUPS:
        group = by_name.get(name)
        if not group:
            continue
        athletes: list[NflGameDetailBoxAthlete] = []
        for row in group.get("athletes") or []:
            if not isinstance(row, dict):
                continue
            athlete = row.get("athlete") or {}
            athletes.append(
                NflGameDetailBoxAthlete(
                    name=str(athlete.get("displayName") or athlete.get("shortName") or ""),
                    espn_athlete_id=str(athlete.get("id") or "").strip() or None,
                    headshot_url=_headshot(athlete if isinstance(athlete, dict) else {}),
                    stats=[str(value) for value in (row.get("stats") or [])],
                )
            )
        if not athletes:
            continue
        groups.append(
            NflGameDetailBoxGroup(
                name=name,  # type: ignore[arg-type]
                columns=[str(label) for label in (group.get("labels") or [])],
                athletes=athletes,
            )
        )
    return groups


def _box_score(payload: dict, away_id: str, home_id: str) -> NflGameDetailBoxScore | None:
    blocks = ((payload.get("boxscore") or {}).get("players") or [])
    if not isinstance(blocks, list) or not blocks:
        return None
    by_id: dict[str, list[NflGameDetailBoxGroup]] = {}
    for block in blocks:
        if not isinstance(block, dict):
            continue
        team = block.get("team") or {}
        team_id = str(team.get("id") or "")
        by_id[team_id] = _box_groups(block)
    away = by_id.get(away_id) or []
    home = by_id.get(home_id) or []
    if not away and not home:
        return None
    return NflGameDetailBoxScore(away=away, home=home)


def _stat_map(team_block: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for stat in team_block.get("statistics") or []:
        if not isinstance(stat, dict):
            continue
        name = str(stat.get("name") or "")
        value = str(stat.get("displayValue") or stat.get("value") or "").strip()
        if name and value:
            out[name] = value
    return out


def _format_team_stat_value(key: str, value: str) -> str:
    if key == "third_down":
        return value.replace("-", "/", 1)
    if key == "penalties":
        return value.replace("-", "–", 1)
    return value


def _team_stats(payload: dict) -> list[NflGameDetailTeamStat]:
    teams = ((payload.get("boxscore") or {}).get("teams") or [])
    by_side: dict[str, dict[str, str]] = {"away": {}, "home": {}}
    for team in teams:
        if not isinstance(team, dict):
            continue
        side = str(team.get("homeAway") or "")
        if side in by_side:
            by_side[side] = _stat_map(team)
    rows: list[NflGameDetailTeamStat] = []
    for espn_name, label, key in _TEAM_STATS:
        away_value = by_side["away"].get(espn_name)
        home_value = by_side["home"].get(espn_name)
        if away_value is None and home_value is None:
            continue
        rows.append(
            NflGameDetailTeamStat(
                key=key,
                label=label,
                away_value=_format_team_stat_value(key, away_value) if away_value else "–",
                home_value=_format_team_stat_value(key, home_value) if home_value else "–",
            )
        )
    return rows


def last_name_from_full(full_name: str) -> str:
    parts = full_name.strip().split()
    while len(parts) > 1 and parts[-1].rstrip(".").lower() in _GENERATION_SUFFIXES:
        parts.pop()
    return parts[-1] if parts else full_name


def _headshot_url(athlete: dict) -> str | None:
    headshot = athlete.get("headshot")
    if isinstance(headshot, dict):
        href = str(headshot.get("href") or "").strip()
        return href or None
    if isinstance(headshot, str):
        return headshot.strip() or None
    return None


def _parse_leader_yards(display_value: str) -> tuple[float | None, str]:
    match = _YARDS_RE.search(display_value)
    if match:
        raw = match.group(1).replace(",", "")
        try:
            yards = float(raw)
        except ValueError:
            return None, display_value
        shown = str(int(yards)) if yards.is_integer() else str(yards)
        return yards, shown
    try:
        yards = float(display_value.replace(",", ""))
    except ValueError:
        return None, display_value
    shown = str(int(yards)) if yards.is_integer() else str(yards)
    return yards, shown


def _last_five_by_team(payload: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for block in payload.get("lastFiveGames") or []:
        if not isinstance(block, dict):
            continue
        team_id = str((block.get("team") or {}).get("id") or "")
        wins = losses = ties = 0
        for event in block.get("events") or []:
            if not isinstance(event, dict):
                continue
            result = str(event.get("gameResult") or "").strip().upper()
            if result == "W":
                wins += 1
            elif result == "L":
                losses += 1
            elif result == "T":
                ties += 1
        if not team_id or wins + losses + ties == 0:
            continue
        record = f"{wins}-{losses}"
        if ties:
            record = f"{record}-{ties}"
        out[team_id] = record
    return out


def _matchup_prediction(payload: dict) -> NflGameDetailMatchupPrediction | None:
    predictor = payload.get("predictor")
    if not isinstance(predictor, dict):
        return None
    try:
        away = float((predictor.get("awayTeam") or {}).get("gameProjection"))
        home = float((predictor.get("homeTeam") or {}).get("gameProjection"))
    except (TypeError, ValueError):
        return None
    return NflGameDetailMatchupPrediction(
        away_win_pct=round(away),
        home_win_pct=round(home),
        source_label="ESPN game projection",
    )


def _leader_candidate(
    blocks: list,
    *,
    team_id: str,
    team_abbrev: str,
    side: str,
    espn_name: str,
    key: str,
    label: str,
) -> tuple[NflGameLeaderCard, float] | None:
    for block in blocks:
        if not isinstance(block, dict):
            continue
        if str((block.get("team") or {}).get("id") or "") != team_id:
            continue
        for cat in block.get("leaders") or []:
            if not isinstance(cat, dict) or str(cat.get("name") or "") != espn_name:
                continue
            entry = (cat.get("leaders") or [None])[0] or {}
            if not isinstance(entry, dict):
                return None
            athlete = entry.get("athlete") or {}
            if not isinstance(athlete, dict):
                return None
            name = str(athlete.get("displayName") or "").strip()
            display = str(entry.get("displayValue") or "").strip()
            yards, value = _parse_leader_yards(display)
            if not name or yards is None:
                return None
            rank_raw = entry.get("rank")
            try:
                rank = int(rank_raw) if rank_raw is not None else None
            except (TypeError, ValueError):
                rank = None
            card = NflGameLeaderCard(
                key=key,  # type: ignore[arg-type]
                label=label,
                rank=rank,
                value=value,
                player_id=str(athlete.get("id") or "").strip(),
                name=name,
                last_name=last_name_from_full(name),
                team_abbrev=team_abbrev,
                side=side,  # type: ignore[arg-type]
                headshot_url=_headshot_url(athlete),
            )
            return card, yards
    return None


def _game_leaders(
    payload: dict,
    away: NflGameDetailTeam,
    home: NflGameDetailTeam,
) -> NflGameLeaders | None:
    blocks = payload.get("leaders")
    if not isinstance(blocks, list) or not blocks:
        return None
    cards: list[NflGameLeaderCard] = []
    for espn_name, key, label in _GAME_LEADER_KEYS:
        away_pick = _leader_candidate(
            blocks,
            team_id=away.id,
            team_abbrev=away.abbrev,
            side="away",
            espn_name=espn_name,
            key=key,
            label=label,
        )
        home_pick = _leader_candidate(
            blocks,
            team_id=home.id,
            team_abbrev=home.abbrev,
            side="home",
            espn_name=espn_name,
            key=key,
            label=label,
        )
        winner: NflGameLeaderCard | None = None
        if away_pick and home_pick:
            winner = away_pick[0] if away_pick[1] >= home_pick[1] else home_pick[0]
        elif away_pick:
            winner = away_pick[0]
        elif home_pick:
            winner = home_pick[0]
        if winner is not None:
            cards.append(winner)
    if not cards:
        return None
    return NflGameLeaders(leaders=cards)


def _injuries_for_team(blocks: list, team_id: str) -> list[NflGameDetailInjury]:
    rows: list[NflGameDetailInjury] = []
    for block in blocks:
        if not isinstance(block, dict):
            continue
        if str((block.get("team") or {}).get("id") or "") != team_id:
            continue
        for item in block.get("injuries") or []:
            if not isinstance(item, dict):
                continue
            athlete = item.get("athlete") or {}
            if not isinstance(athlete, dict):
                continue
            name = str(athlete.get("displayName") or "").strip()
            if not name:
                continue
            pos = athlete.get("position") or {}
            position = (
                str(pos.get("abbreviation") or "").strip() or None
                if isinstance(pos, dict)
                else None
            )
            details = item.get("details") or {}
            detail = (
                str(details.get("type") or "").strip() or None
                if isinstance(details, dict)
                else None
            )
            status = str(item.get("status") or "").strip() or "Unknown"
            rows.append(
                NflGameDetailInjury(
                    name=name, position=position, status=status, detail=detail
                )
            )
    return rows


def _injuries(
    payload: dict, away_id: str, home_id: str
) -> NflGameDetailInjuries | None:
    blocks = payload.get("injuries")
    if not isinstance(blocks, list):
        return None
    away = _injuries_for_team(blocks, away_id)
    home = _injuries_for_team(blocks, home_id)
    if not away and not home:
        return None
    return NflGameDetailInjuries(away=away, home=home)


def _float_stat(raw: object) -> float | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _season_line(team_block: dict) -> NflSeasonTeamStatLine:
    values: dict[str, float | None] = {field: None for _, field in _SEASON_TEAM_STATS}
    for stat in team_block.get("statistics") or []:
        if not isinstance(stat, dict):
            continue
        name = str(stat.get("name") or "")
        for espn_name, field in _SEASON_TEAM_STATS:
            if name == espn_name:
                values[field] = _float_stat(stat.get("displayValue") or stat.get("value"))
    return NflSeasonTeamStatLine(**values)


def _season_team_stats(payload: dict) -> NflSeasonTeamStatsPair | None:
    teams = ((payload.get("boxscore") or {}).get("teams") or [])
    by_side: dict[str, dict] = {}
    for team in teams:
        if not isinstance(team, dict):
            continue
        side = str(team.get("homeAway") or "")
        if side in {"away", "home"}:
            by_side[side] = team
    if "away" not in by_side or "home" not in by_side:
        return None
    return NflSeasonTeamStatsPair(
        away=_season_line(by_side["away"]),
        home=_season_line(by_side["home"]),
    )


def _offense_positions(payload: dict) -> dict[str, dict]:
    for chart in payload.get("depthchart") or []:
        if not isinstance(chart, dict):
            continue
        positions = chart.get("positions") or {}
        if isinstance(positions, dict) and "qb" in positions:
            return positions
    return {}


def _starter_from_slot(
    positions: dict,
    slot: str,
    label: str,
    jerseys: dict[str, str] | None = None,
) -> NflGameDetailStarter | None:
    block = positions.get(slot) or {}
    athletes = block.get("athletes") or [] if isinstance(block, dict) else []
    athlete = athletes[0] if athletes and isinstance(athletes[0], dict) else None
    if athlete is None:
        return None
    name = str(athlete.get("displayName") or "").strip()
    if not name:
        return None
    jersey_raw = athlete.get("jersey")
    jersey = str(jersey_raw).strip() if jersey_raw not in (None, "") else None
    if jersey is None and jerseys:
        player_id = str(athlete.get("id") or "").strip()
        jersey = jerseys.get(player_id)
    gtd = False
    for injury in athlete.get("injuries") or []:
        if not isinstance(injury, dict):
            continue
        status = str(injury.get("status") or "").strip().lower()
        if status in {"questionable", "gtd"}:
            gtd = True
            break
    return NflGameDetailStarter(
        jersey=jersey,
        name=name,
        position=label,
        gtd=gtd,
    )


def projected_starters_from_depth_charts(
    away_chart: dict,
    home_chart: dict,
    *,
    away_jerseys: dict[str, str] | None = None,
    home_jerseys: dict[str, str] | None = None,
) -> NflGameDetailProjectedStarters | None:
    away_pos = _offense_positions(away_chart)
    home_pos = _offense_positions(home_chart)
    away = [
        starter
        for slot, label in _OFFENSE_STARTER_SLOTS
        if (starter := _starter_from_slot(away_pos, slot, label, away_jerseys))
        is not None
    ]
    home = [
        starter
        for slot, label in _OFFENSE_STARTER_SLOTS
        if (starter := _starter_from_slot(home_pos, slot, label, home_jerseys))
        is not None
    ]
    if not away or not home:
        return None
    return NflGameDetailProjectedStarters(
        note="from each team's depth chart",
        away=away,
        home=home,
    )


async def _safe_roster_jerseys(team_id: str) -> dict[str, str]:
    # nfl_roster imports last_name_from_full from this module.
    from app.providers.espn.nfl_roster import fetch_espn_roster, jersey_by_player_id

    try:
        payload = await fetch_espn_roster(team_id)
    except Exception as exc:
        logger.warning("NFL roster unavailable for team %s: %s", team_id, exc)
        return {}
    return jersey_by_player_id(payload if isinstance(payload, dict) else {})


async def _attach_projected_starters(detail: NflGameDetail) -> NflGameDetail:
    try:
        away_chart, home_chart, away_jerseys, home_jerseys = await asyncio.gather(
            fetch_espn_depth_chart(detail.away.id),
            fetch_espn_depth_chart(detail.home.id),
            _safe_roster_jerseys(detail.away.id),
            _safe_roster_jerseys(detail.home.id),
        )
    except Exception as exc:
        logger.warning(
            "NFL depth charts unavailable for game %s: %s",
            detail.espn_event_id,
            exc,
        )
        return detail
    starters = projected_starters_from_depth_charts(
        away_chart,
        home_chart,
        away_jerseys=away_jerseys,
        home_jerseys=home_jerseys,
    )
    if starters is None:
        return detail
    return detail.model_copy(update={"projected_starters": starters})


async def get_nfl_player_index() -> dict:
    # nfl_roster imports last_name_from_full from this module.
    from app.providers.espn.nfl_roster import get_nfl_player_index as load_index

    return await load_index()


def headshot_url_for(espn_id: str) -> str:
    from app.providers.espn.nfl_roster import headshot_url_for as roster_headshot

    return roster_headshot(espn_id)


def _tip_date(game_date: str | None) -> date:
    text = (game_date or "")[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return datetime.now(ET).date()


def _one_decimal(value: float) -> str:
    return f"{value:.1f}"


def _table_rows(name: str) -> list[dict]:
    table = load_nfl_table(name)
    if hasattr(table, "to_dicts"):
        return list(table.to_dicts())
    return [row for row in table if isinstance(row, dict)]


def _roster_teams(roster: dict[str, dict]) -> dict[str, str]:
    teams: dict[str, str] = {}
    for key, entry in roster.items():
        abbrev = str((entry or {}).get("team_abbrev") or "").strip()
        match_key = match_player_key(str((entry or {}).get("name") or key))
        if abbrev and match_key and match_key not in teams:
            teams[match_key] = abbrev
    return teams


def _identities_from_roster(roster: dict[str, dict]) -> dict[str, dict[str, str | None]]:
    found: dict[str, dict[str, str | None]] = {}
    for key, entry in roster.items():
        espn_id = str((entry or {}).get("espn_id") or "").strip()
        match_key = match_player_key(str((entry or {}).get("name") or key))
        if not espn_id or not match_key or match_key in found:
            continue
        found[match_key] = {
            "player_id": espn_id,
            "headshot_url": (entry or {}).get("headshot_url") or headshot_url_for(espn_id),
        }
    return found


def _injury_pairs(detail: NflGameDetail) -> list[tuple[str, str]]:
    block = detail.injuries
    if block is None:
        return []
    rows = list(block.away) + list(block.home)
    return [(injury.name, injury.status) for injury in rows]


async def _attach_hot_streaks(detail: NflGameDetail) -> NflGameDetail:
    """Last-three heaters for a scheduled NFL preview. Failures stay off the page."""
    if detail.status != "scheduled":
        return detail
    player_rows = _table_rows("player_week")
    schedules = _table_rows("schedules")
    try:
        roster = await get_nfl_player_index()
    except Exception as exc:
        logger.warning("NFL hot streak roster unavailable: %s", exc)
        roster = {}
    identities = _identities_from_roster(roster)
    picks = pick_hot_streaks(
        player_rows,
        schedules,
        away_abbrev=detail.away.abbrev,
        home_abbrev=detail.home.abbrev,
        tip_date=_tip_date(detail.game_date),
        roster_teams=_roster_teams(roster),
        injuries=_injury_pairs(detail),
    )
    if not picks:
        return detail
    players: list[NflHotStreakPlayer] = []
    for pick in picks:
        identity = identities.get(pick["player_key"]) or {}
        team = detail.away if pick["side"] == "away" else detail.home
        last3 = _one_decimal(float(pick["last3_avg"]))
        season = _one_decimal(float(pick["season_avg"]))
        diff = _one_decimal(float(last3) - float(season))
        players.append(
            NflHotStreakPlayer(
                stat=pick["stat"],
                label=pick["label"],
                player_id=identity.get("player_id"),
                player_key=pick["player_key"],
                name=pick["name"],
                team_abbrev=team.abbrev,
                side=pick["side"],
                headshot_url=identity.get("headshot_url"),
                last3_avg=last3,
                season_avg=season,
                diff=diff,
                games=[float(value) for value in pick["games"]],
            )
        )
    return detail.model_copy(update={"hot_streaks": NflHotStreaks(players=players)})


def normalize_espn_summary(
    payload: dict[str, Any],
    *,
    espn_event_id: str,
    fetched_at: str,
) -> NflGameDetail:
    comp = _header_competition(payload)
    away_c, home_c = _competitors(comp)
    status_block = comp.get("status") or {}
    start = str(comp.get("date") or "")
    status, status_label = _espn_status(
        status_block if isinstance(status_block, dict) else {},
        start,
    )
    game_info = payload.get("gameInfo") or {}
    if not isinstance(game_info, dict):
        game_info = {}
    venue, venue_city, venue_state = _venue(game_info)
    situation, last_play_text = _situation(payload)
    last_5 = _last_five_by_team(payload) if status == "scheduled" else {}
    away = _team(
        away_c,
        FALLBACK_AWAY_COLOR,
        last_5=last_5.get(str((away_c.get("team") or {}).get("id") or "")),
    )
    home = _team(
        home_c,
        FALLBACK_HOME_COLOR,
        last_5=last_5.get(str((home_c.get("team") or {}).get("id") or "")),
    )
    pregame = status == "scheduled"
    return NflGameDetail(
        espn_event_id=espn_event_id,
        status=status,
        status_label=status_label,
        game_date=_game_date(comp),
        kickoff=_kickoff(comp),
        venue=venue,
        venue_city=venue_city,
        venue_state=venue_state,
        broadcast=_broadcast(comp),
        officials=_officials(game_info),
        away=away,
        home=home,
        line_score=_line_score(comp),
        situation=situation,
        last_play_text=last_play_text,
        scoring_plays=_scoring_plays(payload),
        drives=_drives(payload),
        win_probability=_win_probability(payload),
        box_score=_box_score(payload, away.id, home.id),
        team_stats=_team_stats(payload),
        matchup_prediction=_matchup_prediction(payload) if pregame else None,
        projected_starters=None,
        season_team_stats=_season_team_stats(payload) if pregame else None,
        game_leaders=_game_leaders(payload, away, home) if pregame else None,
        injuries=_injuries(payload, away.id, home.id) if pregame else None,
        fetched_at=fetched_at,
    )
