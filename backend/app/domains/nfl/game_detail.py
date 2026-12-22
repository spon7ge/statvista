from __future__ import annotations

import logging
import re
import time
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from app.domains.nfl.schemas_game_detail import (
    NflGameDetail,
    NflGameDetailBoxAthlete,
    NflGameDetailBoxGroup,
    NflGameDetailBoxScore,
    NflGameDetailDrive,
    NflGameDetailLineScore,
    NflGameDetailOfficial,
    NflGameDetailScoringPlay,
    NflGameDetailSituation,
    NflGameDetailTeam,
    NflGameDetailTeamStat,
    NflGameDetailWinProbability,
    NflGameDetailWinProbabilityPoint,
)
from app.domains.nfl.scoreboard import _espn_status, _espn_team_record

logger = logging.getLogger(__name__)

ESPN_SUMMARY_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary"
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
_TEAM_STATS = (
    ("firstDowns", "1st Downs", "first_downs"),
    ("totalYards", "Total Yards", "total_yards"),
    ("netPassingYards", "Passing", "passing"),
    ("rushingYards", "Rushing", "rushing"),
    ("completionAttempts", "Comp/Att", "comp_att"),
    ("thirdDownEff", "3rd down", "third_down"),
    ("redZoneAttempts", "Red Zone", "red_zone"),
    ("turnovers", "Turnovers", "turnovers"),
    ("totalPenaltiesYards", "Penalties", "penalties"),
    ("possessionTime", "Possession", "possession"),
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


def _team(competitor: dict, fallback: str) -> NflGameDetailTeam:
    team = competitor.get("team") or {}
    return NflGameDetailTeam(
        id=str(team.get("id") or ""),
        abbrev=str(team.get("abbreviation") or "").strip().upper(),
        name=str(team.get("displayName") or team.get("name") or ""),
        score=_score(competitor.get("score")),
        color=_color(team.get("color"), fallback),
        logo_url=_logo_url(team if isinstance(team, dict) else {}),
        record=_espn_team_record(competitor),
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
                away_value=away_value or "–",
                home_value=home_value or "–",
            )
        )
    return rows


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
    away = _team(away_c, FALLBACK_AWAY_COLOR)
    home = _team(home_c, FALLBACK_HOME_COLOR)
    return NflGameDetail(
        espn_event_id=espn_event_id,
        status=status,
        status_label=status_label,
        game_date=_game_date(comp),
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
        fetched_at=fetched_at,
    )
