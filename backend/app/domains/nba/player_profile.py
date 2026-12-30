"""NBA player profile from nightly logs and ESPN bio/career feeds.

Pages never call stats.nba.com. Career averages come from ESPN's career
totals row, not from averaging season averages.
"""

from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any

from app.core.outbound_cache import get_json
from app.domains.betting.season_log_aggregates import (
    average_line,
    opponent_of,
    side_of,
)
from app.domains.betting.season_log_cache import (
    read_cached_logs,
    season_label,
    season_logs_status,
)
from app.domains.betting.season_log_index import cached_player_index
from app.domains.nba.game_players import _float
from app.domains.nba.player_advanced import attach_advanced
from app.domains.nba.player_slug import player_slug, resolve_nba_player_key
from app.domains.nba.player_splits import season_splits
from app.domains.nba.schemas_player_profile import (
    PlayerProfileAdvancedStats,
    PlayerProfileAverages,
    PlayerProfileBio,
    PlayerProfileGame,
    PlayerProfileResponse,
    PlayerProfileSeason,
    PlayerProfileSeasonLine,
)
from app.providers.espn.nba_roster import (
    ESPN_ROSTER_URL,
    ESPN_TIMEOUT_SECONDS,
    _ESPN_HEADERS,
    headshot_url_for,
    norm_player_name,
)

logger = logging.getLogger(__name__)

ESPN_ATHLETE_URL = (
    "https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{id}"
)
BIO_TTL_SECONDS = 86400.0
CAREER_TTL_SECONDS = 21600.0
ROSTER_TTL_SECONDS = 900.0
_COMPETITIVE = {"Regular Season", "Playoffs"}
_DOB = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_ORDINAL_SEASON = re.compile(r"^(\d+)")
_HEIGHT_SPACE = re.compile(r"'\s+")
_ESPN_TEAM_ABBREV = {
    "1": "ATL",
    "2": "BOS",
    "3": "NOP",
    "4": "CHI",
    "5": "CLE",
    "6": "DAL",
    "7": "DEN",
    "8": "DET",
    "9": "GSW",
    "10": "HOU",
    "11": "IND",
    "12": "LAC",
    "13": "LAL",
    "14": "MIA",
    "15": "MIL",
    "16": "MIN",
    "17": "BKN",
    "18": "NYK",
    "19": "ORL",
    "20": "PHI",
    "21": "PHX",
    "22": "POR",
    "23": "SAC",
    "24": "SAS",
    "25": "OKC",
    "26": "UTA",
    "27": "WAS",
    "28": "TOR",
    "29": "MEM",
    "30": "CHA",
}


class EspnUnavailable(Exception):
    """ESPN is down and the logs do not have this player."""


async def get_player_profile(slug: str) -> PlayerProfileResponse:
    key, index, espn_ok = await resolve_nba_player_key(slug)
    logs = read_cached_logs("nba")
    status = season_logs_status("nba")
    indexed = cached_player_index(
        logs.get("player_base") or [],
        league="nba",
        bucket="player_base",
        fetched_at=status["fetched_at"],
    )
    rows = indexed.get(key) or [] if key else []
    if not key:
        if not espn_ok:
            raise EspnUnavailable("Player is temporarily unavailable")
        raise LookupError("Player not found")

    espn_entry = _espn_entry(index, key)
    espn_id = str((espn_entry or {}).get("espn_id") or "") or None
    bio_payload = await _espn_athlete(espn_id, stats=False) if espn_id else None
    stats_payload = await _espn_athlete(espn_id, stats=True) if espn_id else None
    roster_athlete = None
    if bio_payload is not None:
        roster_athlete = await _roster_athlete(bio_payload, espn_id)

    bio = _bio(bio_payload, roster_athlete) if bio_payload is not None else None
    career = _career(stats_payload) if stats_payload is not None else None
    seasons = _seasons(stats_payload) if stats_payload is not None else []

    newest = rows[0] if rows else None
    name = _name(bio_payload, newest, key)
    seasons = attach_advanced(seasons, key=key, name=name, logs=logs)
    team_abbrev, team_name = _team(bio_payload, espn_entry, newest)
    team_color, team_alternate_color = _team_colors(bio_payload)
    headshot = headshot_url_for(espn_id) if espn_id else None

    regular = [row for row in rows if row.get("SEASON_TYPE") == "Regular Season"]
    season_line = _season(regular)
    l10_line = _season(regular[:10])
    l10 = (
        PlayerProfileAverages(**l10_line.model_dump(exclude={"label"}))
        if l10_line is not None
        else None
    )
    splits = season_splits(regular, season_label("nba"))
    # Recents needs the full current season. Overview still shows the first five.
    games = [
        _game(row, logs.get("team_base") or [])
        for row in rows
        if row.get("SEASON_TYPE") in _COMPETITIVE
    ]

    return PlayerProfileResponse(
        name=name,
        slug=player_slug(name) or slug,
        team_abbrev=team_abbrev,
        team_name=team_name,
        team_color=team_color,
        team_alternate_color=team_alternate_color,
        headshot_url=headshot,
        bio=bio,
        season=season_line,
        career=career,
        l10=l10,
        seasons=seasons,
        splits=splits,
        games=games,
    )


def _espn_entry(index: dict, key: str) -> dict | None:
    if key in index:
        return index[key]
    for name, entry in index.items():
        if norm_player_name(name) == key or name == key:
            return entry
    return None


async def _espn_athlete(espn_id: str, *, stats: bool) -> dict | None:
    suffix = "/stats" if stats else ""
    ttl = CAREER_TTL_SECONDS if stats else BIO_TTL_SECONDS
    kind = "stats" if stats else "bio"
    try:
        payload = await get_json(
            f"espn:nba:athlete:{kind}:{espn_id}",
            ESPN_ATHLETE_URL.format(id=espn_id) + suffix,
            ttl_seconds=ttl,
            timeout_seconds=ESPN_TIMEOUT_SECONDS,
            headers=_ESPN_HEADERS,
        )
    except Exception as exc:
        logger.warning("ESPN NBA athlete %s %s failed: %s", kind, espn_id, exc)
        return None
    return payload if isinstance(payload, dict) else None


async def _roster_athlete(bio_payload: dict, espn_id: str | None) -> dict | None:
    athlete = bio_payload.get("athlete") if isinstance(bio_payload, dict) else None
    team = athlete.get("team") if isinstance(athlete, dict) else None
    team_id = str((team or {}).get("id") or "").strip()
    if not team_id or not espn_id:
        return None
    try:
        payload = await get_json(
            f"espn:nba:roster:{team_id}",
            ESPN_ROSTER_URL.format(team_id=team_id),
            ttl_seconds=ROSTER_TTL_SECONDS,
            timeout_seconds=ESPN_TIMEOUT_SECONDS,
            headers=_ESPN_HEADERS,
        )
    except Exception as exc:
        logger.warning("ESPN NBA roster %s failed: %s", team_id, exc)
        return None
    athletes = payload.get("athletes") if isinstance(payload, dict) else None
    if not isinstance(athletes, list):
        return None
    for row in athletes:
        if isinstance(row, dict) and str(row.get("id") or "") == espn_id:
            return row
    return None


def _bio(bio_payload: dict, roster: dict | None) -> PlayerProfileBio:
    athlete = bio_payload.get("athlete") if isinstance(bio_payload.get("athlete"), dict) else {}
    roster = roster or {}
    position = _position(athlete) or _position(roster)
    jersey = _text(athlete.get("jersey")) or _text(roster.get("jersey"))
    birth = _birth_date(athlete.get("displayDOB")) or _iso_date(roster.get("dateOfBirth"))
    height = _height(athlete.get("displayHeight") or roster.get("displayHeight"))
    weight = _text(athlete.get("displayWeight") or roster.get("displayWeight"))
    years = _experience_years(roster, athlete)
    return PlayerProfileBio(
        position=position,
        jersey=jersey,
        birth_date=birth,
        age=_age(birth),
        height=height,
        weight=weight,
        experience_years=years,
    )


def _career(payload: dict) -> PlayerProfileAverages | None:
    averages = _category(payload, "averages")
    totals_cat = _category(payload, "totals")
    if averages is None:
        return None
    names = averages.get("names")
    career_avgs = averages.get("totals")
    if not isinstance(names, list) or not isinstance(career_avgs, list):
        return None
    values = {str(name): career_avgs[i] if i < len(career_avgs) else None for i, name in enumerate(names)}
    gp = _int(values.get("gamesPlayed"))
    if gp is None:
        return None
    ts_pct = None
    if totals_cat is not None and isinstance(totals_cat.get("totals"), list):
        total_names = totals_cat.get("names") or []
        total_vals = totals_cat.get("totals") or []
        totals = {
            str(name): total_vals[i] if i < len(total_vals) else None
            for i, name in enumerate(total_names)
        }
        _fgm, fga = _made_attempted(totals.get("fieldGoalsMade-fieldGoalsAttempted"))
        _ftm, fta = _made_attempted(totals.get("freeThrowsMade-freeThrowsAttempted"))
        pts = _float(totals.get("points"))
        ts_pct = _ts_pct(pts, fga, fta)
    return PlayerProfileAverages(
        gp=gp,
        ppg=_float(values.get("avgPoints")),
        rpg=_float(values.get("avgRebounds")),
        apg=_float(values.get("avgAssists")),
        spg=_float(values.get("avgSteals")),
        bpg=_float(values.get("avgBlocks")),
        mpg=_float(values.get("avgMinutes")),
        fg_pct=_float(values.get("fieldGoalPct")),
        fg3_pct=_float(values.get("threePointFieldGoalPct")),
        ft_pct=_float(values.get("freeThrowPct")),
        ts_pct=ts_pct,
    )


def _stat_map(names: Any, values: Any) -> dict[str, Any]:
    if not isinstance(names, list) or not isinstance(values, list):
        return {}
    return {
        str(name): values[i] if i < len(values) else None
        for i, name in enumerate(names)
    }


def _averages_from_maps(
    avgs: dict[str, Any],
    totals: dict[str, Any] | None,
) -> PlayerProfileAverages | None:
    gp = _int(avgs.get("gamesPlayed"))
    if gp is None:
        return None
    ts_pct = None
    if totals:
        _fgm, fga = _made_attempted(totals.get("fieldGoalsMade-fieldGoalsAttempted"))
        _ftm, fta = _made_attempted(totals.get("freeThrowsMade-freeThrowsAttempted"))
        ts_pct = _ts_pct(_float(totals.get("points")), fga, fta)
    return PlayerProfileAverages(
        gp=gp,
        ppg=_float(avgs.get("avgPoints")),
        rpg=_float(avgs.get("avgRebounds")),
        apg=_float(avgs.get("avgAssists")),
        spg=_float(avgs.get("avgSteals")),
        bpg=_float(avgs.get("avgBlocks")),
        mpg=_float(avgs.get("avgMinutes")),
        fg_pct=_float(avgs.get("fieldGoalPct")),
        fg3_pct=_float(avgs.get("threePointFieldGoalPct")),
        ft_pct=_float(avgs.get("freeThrowPct")),
        ts_pct=ts_pct,
    )


def _season_rows(category: dict | None) -> list[dict[str, Any]]:
    if category is None:
        return []
    rows = category.get("statistics")
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _is_totals_row(row: dict[str, Any]) -> bool:
    slug = str(row.get("teamSlug") or "")
    return slug.casefold().endswith("totals")


def _season_key(row: dict[str, Any]) -> tuple[int, str]:
    season = row.get("season") if isinstance(row.get("season"), dict) else {}
    year = _int(season.get("year")) or 0
    label = _text(season.get("displayName")) or str(year)
    return year, label


def _seasons(payload: dict) -> list[PlayerProfileSeasonLine]:
    averages = _category(payload, "averages")
    totals_cat = _category(payload, "totals")
    avg_names = averages.get("names") if averages else None
    total_names = totals_cat.get("names") if totals_cat else None
    grouped: dict[tuple[int, str], list[dict[str, Any]]] = {}
    for row in _season_rows(averages):
        grouped.setdefault(_season_key(row), []).append(row)
    totals_by_key: dict[tuple[tuple[int, str], str], dict[str, Any]] = {}
    for row in _season_rows(totals_cat):
        totals_by_key[(_season_key(row), str(row.get("teamSlug") or ""))] = _stat_map(
            total_names, row.get("stats")
        )

    lines: list[PlayerProfileSeasonLine] = []
    for key in sorted(grouped, reverse=True):
        rows = grouped[key]
        chosen = next((row for row in rows if _is_totals_row(row)), None)
        picked = [chosen] if chosen is not None else rows
        for row in picked:
            totals = totals_by_key.get((key, str(row.get("teamSlug") or "")))
            averages_line = _averages_from_maps(
                _stat_map(avg_names, row.get("stats")),
                totals,
            )
            if averages_line is None:
                continue
            team_id = str(row.get("teamId") or "")
            team_abbrev = "TOT" if _is_totals_row(row) else _ESPN_TEAM_ABBREV.get(team_id)
            lines.append(
                PlayerProfileSeasonLine(
                    label=key[1],
                    team_abbrev=team_abbrev,
                    advanced=_advanced(averages_line, totals),
                    **averages_line.model_dump(),
                )
            )
    return lines


def _ratio(
    numerator: float | None,
    denominator: float | None,
    scale: float = 1.0,
    digits: int = 1,
) -> float | None:
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return round(numerator / denominator * scale, digits)


def _advanced(
    averages: PlayerProfileAverages, totals: dict[str, Any] | None
) -> PlayerProfileAdvancedStats | None:
    if not totals:
        return None
    fgm, fga = _made_attempted(totals.get("fieldGoalsMade-fieldGoalsAttempted"))
    fg3m, _fg3a = _made_attempted(
        totals.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted")
    )
    assists = _float(totals.get("assists"))
    turnovers = _float(totals.get("turnovers"))
    efg = fgm + 0.5 * fg3m if fgm is not None and fg3m is not None else None
    return PlayerProfileAdvancedStats(
        gp=averages.gp,
        min=averages.mpg,
        ts_pct=averages.ts_pct,
        efg_pct=_ratio(efg, fga, 100),
        ast_to=_ratio(assists, turnovers, digits=2),
    )


def _season(rows: list[dict[str, Any]]) -> PlayerProfileSeason | None:
    line = average_line(rows)
    if line is None:
        return None
    pts = _sum(rows, "PTS")
    fga = _sum(rows, "FGA")
    fta = _sum(rows, "FTA")
    return PlayerProfileSeason(
        label=season_label("nba"),
        gp=int(line["gp"]),
        ppg=line["pts"],
        rpg=line["reb"],
        apg=line["ast"],
        spg=line["stl"],
        bpg=line["blk"],
        mpg=line["min"],
        fg_pct=line["fg_pct"],
        fg3_pct=line["fg3_pct"],
        ft_pct=line["ft_pct"],
        ts_pct=_ts_pct(pts, fga, fta),
    )


def _game(row: dict[str, Any], team_rows: list) -> PlayerProfileGame:
    game_id = str(row.get("GAME_ID") or "")
    team_id = str(row.get("TEAM_ID") or "")
    team = next(
        (
            item
            for item in team_rows
            if isinstance(item, dict)
            and str(item.get("GAME_ID") or "") == game_id
            and str(item.get("TEAM_ID") or "") == team_id
        ),
        None,
    )
    team_score = None
    opp_score = None
    if team is not None:
        pts = _float(team.get("PTS"))
        plus = _float(team.get("PLUS_MINUS"))
        if pts is not None:
            team_score = int(round(pts))
            if plus is not None:
                opp_score = int(round(pts - plus))
    pts = _float(row.get("PTS"))
    fga = _float(row.get("FGA"))
    fta = _float(row.get("FTA"))
    wl = str(row.get("WL") or "").upper() or None
    return PlayerProfileGame(
        date=str(row.get("GAME_DATE") or "")[:10],
        home_away=side_of(row),
        opp=opponent_of(row),
        wl=wl,
        team_score=team_score,
        opp_score=opp_score,
        min=_float(row.get("MIN")),
        pts=pts,
        reb=_float(row.get("REB")),
        oreb=_float(row.get("OREB")),
        ast=_float(row.get("AST")),
        stl=_float(row.get("STL")),
        blk=_float(row.get("BLK")),
        plus_minus=_float(row.get("PLUS_MINUS")),
        tov=_float(row.get("TOV")),
        pf=_float(row.get("PF")),
        fgm=_float(row.get("FGM")),
        fga=fga,
        fg3m=_float(row.get("FG3M")),
        fg3a=_float(row.get("FG3A")),
        ftm=_float(row.get("FTM")),
        fta=fta,
        ts_pct=_ts_pct(pts, fga, fta),
    )


def _name(bio_payload: dict | None, newest: dict | None, key: str) -> str:
    if bio_payload:
        athlete = bio_payload.get("athlete")
        if isinstance(athlete, dict):
            name = _text(athlete.get("displayName"))
            if name:
                return name
    if newest:
        name = _text(newest.get("PLAYER_NAME"))
        if name:
            return name
    return key


def _team(
    bio_payload: dict | None,
    espn_entry: dict | None,
    newest: dict | None,
) -> tuple[str | None, str | None]:
    if bio_payload:
        athlete = bio_payload.get("athlete")
        team = athlete.get("team") if isinstance(athlete, dict) else None
        if isinstance(team, dict):
            abbrev = _text(team.get("abbreviation"))
            name = _text(team.get("shortDisplayName") or team.get("name"))
            if abbrev:
                return abbrev.upper(), name
    if espn_entry:
        abbrev = _text(espn_entry.get("team_abbrev"))
        if abbrev:
            return abbrev.upper(), None
    if newest:
        abbrev = _text(newest.get("TEAM_ABBREVIATION"))
        name = _text(newest.get("TEAM_NAME"))
        if abbrev:
            return abbrev.upper(), name
    return None, None


def _hex_color(raw: object) -> str | None:
    text = str(raw or "").strip().lstrip("#")
    if len(text) == 6 and all(c in "0123456789abcdefABCDEF" for c in text):
        return f"#{text.upper()}"
    return None


def _team_colors(bio_payload: dict | None) -> tuple[str | None, str | None]:
    athlete = bio_payload.get("athlete") if isinstance(bio_payload, dict) else None
    team = athlete.get("team") if isinstance(athlete, dict) else None
    if not isinstance(team, dict):
        return None, None
    return _hex_color(team.get("color")), _hex_color(team.get("alternateColor"))


def _category(payload: dict, name: str) -> dict | None:
    categories = payload.get("categories") if isinstance(payload, dict) else None
    if not isinstance(categories, list):
        return None
    for category in categories:
        if isinstance(category, dict) and category.get("name") == name:
            return category
    return None


def _position(block: dict) -> str | None:
    position = block.get("position")
    if isinstance(position, dict):
        return _text(position.get("abbreviation"))
    return _text(position)


def _birth_date(raw: Any) -> str | None:
    text = _text(raw)
    if not text:
        return None
    match = _DOB.match(text)
    if not match:
        return _iso_date(text)
    day, month, year = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def _iso_date(raw: Any) -> str | None:
    text = str(raw or "")[:10]
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def _age(birth: str | None, today: date | None = None) -> int | None:
    if not birth:
        return None
    born = date.fromisoformat(birth)
    now = today or date.today()
    years = now.year - born.year
    if (now.month, now.day) < (born.month, born.day):
        years -= 1
    return years


def _experience_years(roster: dict, athlete: dict) -> int | None:
    experience = roster.get("experience")
    if isinstance(experience, dict) and experience.get("years") is not None:
        try:
            return int(experience["years"])
        except (TypeError, ValueError):
            pass
    text = _text(athlete.get("displayExperience"))
    if not text:
        return None
    if text.casefold() == "rookie":
        return 0
    match = _ORDINAL_SEASON.match(text)
    if match:
        season = int(match.group(1))
        return max(season - 1, 0) if "season" in text.casefold() else season
    return None


def _height(raw: Any) -> str | None:
    text = _text(raw)
    if not text:
        return None
    return _HEIGHT_SPACE.sub("'", text)


def _ts_pct(pts: float | None, fga: float | None, fta: float | None) -> float | None:
    if pts is None or fga is None or fta is None:
        return None
    denom = 2 * (fga + 0.44 * fta)
    if denom <= 0:
        return None
    return round(pts / denom * 100, 1)


def _made_attempted(raw: Any) -> tuple[float | None, float | None]:
    text = str(raw or "")
    if "-" not in text:
        return None, None
    made, attempted = text.split("-", 1)
    return _float(made), _float(attempted)


def _sum(rows: list[dict[str, Any]], field: str) -> float | None:
    total = 0.0
    for row in rows:
        value = _float(row.get(field))
        if value is None:
            return None
        total += value
    return total


def _int(raw: Any) -> int | None:
    value = _float(raw)
    if value is None:
        return None
    return int(value)


def _text(raw: Any) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None
