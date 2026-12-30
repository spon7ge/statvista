"""NFL player profile from the weekly nflverse cache and ESPN bio/career feeds.

Pages never download nflverse. Career totals come from ESPN, not from summing
cached seasons. Season, last five, and splits come from cached player_week.
"""

from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import Any

from app.core.outbound_cache import get_json
from app.domains.betting.nfl_log_cache import load_nfl_table
from app.domains.betting.player_match_keys import match_player_key
from app.domains.nfl.kalshi_prediction import canonical_nfl_abbrev
from app.domains.nfl.player_advanced import cached_advanced, espn_advanced
from app.domains.nfl.player_slug import (
    nfl_slug_is_collision,
    player_slug,
    resolve_nfl_player_key,
)
from app.domains.nfl.player_splits import season_splits
from app.domains.nfl.player_stats import game_line, played, position_group, season_line
from app.domains.nfl.schemas_player_profile import (
    NflPlayerProfileBio,
    NflPlayerProfileCareer,
    NflPlayerProfileGame,
    NflPlayerProfileNextGame,
    NflPlayerProfileResponse,
    NflPlayerProfileSeason,
    NflPlayerProfileSeasonLine,
    NflPlayerProfileSplitGroup,
    NflPlayerProfileSplitLine,
)
from app.domains.nfl.schemas_scoreboard import NflGame
from app.domains.nfl.scoreboard import (
    get_scoreboard_for_date,
    get_today_scoreboard,
    slate_et_date,
)
from app.providers.espn.nfl_roster import (
    ESPN_ROSTER_URL,
    ESPN_TIMEOUT_SECONDS,
    ROSTER_OUTBOUND_TTL_SECONDS,
    _ESPN_HEADERS,
    headshot_url_for,
    norm_player_name,
    parse_roster_athletes,
)

logger = logging.getLogger(__name__)

ESPN_ATHLETE_URL = (
    "https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/{id}"
)
BIO_TTL_SECONDS = 86400.0
CAREER_TTL_SECONDS = 21600.0
_NEXT_GAME_LOOKAHEAD_DAYS = 10
_ACTIVE_GAME = {"scheduled", "live", "halftime"}
_COMPETITIVE = {"REG", "POST"}
_DOB = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_ORDINAL_SEASON = re.compile(r"^(\d+)")
_HEIGHT_SPACE = re.compile(r"'\s+")
_STAT_FIELDS = (
    "cmp",
    "att",
    "cmp_pct",
    "pass_yds",
    "pass_td",
    "ints",
    "rtg",
    "rush_att",
    "rush_yds",
    "avg",
    "rush_td",
    "rec",
    "tgt",
    "rec_yds",
    "rec_td",
    "tkl",
    "ast",
    "comb",
    "sack",
    "tfl",
    "pd",
    "fgm",
    "fga",
    "fg_pct",
    "lng",
    "xpm",
    "xpa",
    "pts",
    "punts",
    "punt_yds",
    "ret",
    "ret_yds",
    "ret_td",
)
_ESPN_TEAM_ABBREV = {
    "1": "ATL",
    "2": "BUF",
    "3": "CHI",
    "4": "CIN",
    "5": "CLE",
    "6": "DAL",
    "7": "DEN",
    "8": "DET",
    "9": "GB",
    "10": "TEN",
    "11": "IND",
    "12": "KC",
    "13": "LV",
    "14": "LAR",
    "15": "MIA",
    "16": "MIN",
    "17": "NE",
    "18": "NO",
    "19": "NYG",
    "20": "NYJ",
    "21": "PHI",
    "22": "ARI",
    "23": "PIT",
    "24": "LAC",
    "25": "SF",
    "26": "SEA",
    "27": "TB",
    "28": "WSH",
    "29": "CAR",
    "30": "JAX",
    "33": "BAL",
    "34": "HOU",
}


class EspnUnavailable(Exception):
    """ESPN is down and the cache does not have this player."""


async def get_player_profile(slug: str) -> NflPlayerProfileResponse:
    key, index, espn_ok = await resolve_nfl_player_key(slug)
    if not key:
        if await nfl_slug_is_collision(slug):
            raise LookupError("Player not found")
        if not espn_ok:
            raise EspnUnavailable("Player is temporarily unavailable")
        raise LookupError("Player not found")

    espn_entry = _espn_entry(index, key)
    espn_id = str((espn_entry or {}).get("espn_id") or "") or None
    gsis_id = _pin_gsis_id(key, espn_id)
    week_rows = _enrich_weeks(_player_week_rows(key, gsis_id))
    if not gsis_id:
        gsis_id = _player_id_from_rows(week_rows) or _gsis_from_reg(key)
    scores, _dates = _schedule_maps()

    bio_payload = await _espn_athlete(espn_id, stats=False) if espn_id else None
    stats_payload = await _espn_athlete(espn_id, stats=True) if espn_id else None
    roster_athlete = None
    roster_row = _roster_row(espn_id, gsis_id)
    if bio_payload is not None:
        roster_athlete = await _roster_athlete(bio_payload, espn_id)

    bio = (
        _bio(bio_payload, roster_athlete, roster_row, espn_entry)
        if bio_payload is not None
        else None
    )
    newest = week_rows[0] if week_rows else None
    position = _position_for(bio, espn_entry, newest, roster_row)
    group = position_group(position)

    played_rows = [
        row
        for row in week_rows
        if played(row) and str(row.get("season_type") or "REG").upper() in _COMPETITIVE
    ]
    played_rows.sort(key=_week_order, reverse=True)
    regular = [
        row
        for row in played_rows
        if str(row.get("season_type") or "REG").upper() == "REG"
    ]
    season_year = _season_year(week_rows, roster_row)
    season_label = str(season_year)
    season = _season_card(group, regular, season_label)
    splits = [
        NflPlayerProfileSplitGroup(
            title=str(item.get("title") or ""),
            rows=[
                NflPlayerProfileSplitLine(**_split_fields(row))
                for row in item.get("rows") or []
            ],
        )
        for item in season_splits(group, regular, season_label, scores)
    ]
    # Recents needs the full current season. Overview still shows the first five.
    games = [_game(group, row, scores) for row in played_rows]
    l10 = _season_card(group, regular[:10], "L10")
    seasons = _seasons_tab(group, gsis_id, season_year, stats_payload)
    career = _career(group, stats_payload) if stats_payload is not None else None

    name = _name(bio_payload, newest, espn_entry, key)
    team_abbrev, team_name = _team(bio_payload, espn_entry, newest, roster_row)
    team_color, team_alternate_color = _team_colors(bio_payload)
    headshot = (
        (espn_entry or {}).get("headshot_url")
        or (headshot_url_for(espn_id) if espn_id else None)
    )
    next_game = await _next_game(team_abbrev)

    return NflPlayerProfileResponse(
        name=name,
        slug=player_slug(name) or slug,
        team_abbrev=team_abbrev,
        team_name=team_name,
        team_color=team_color,
        team_alternate_color=team_alternate_color,
        headshot_url=headshot,
        position_group=group,  # type: ignore[arg-type]
        bio=bio,
        season=season,
        career=career,
        l10=l10,
        seasons=seasons,
        splits=splits,
        games=games,
        next_game=next_game,
    )


def _load_table(name: str, *, previous: bool = False):
    try:
        return load_nfl_table(name, previous=previous)
    except Exception as exc:
        logger.warning("nfl %s cache previous=%s unavailable: %s", name, int(previous), exc)
        return None


def _rows(frame: Any) -> list[dict[str, Any]]:
    if frame is None:
        return []
    return [dict(row) for row in frame.iter_rows(named=True)]


def _gsis_for_espn(espn_id: str | None) -> str | None:
    if not espn_id:
        return None
    for row in _rows(_load_table("rosters")):
        if str(row.get("espn_id") or "").strip() == espn_id:
            gsis = str(row.get("gsis_id") or "").strip()
            if gsis:
                return gsis
    return None


def _row_matches_key(row: dict[str, Any], key: str) -> bool:
    for field in ("player_display_name", "full_name", "player_name"):
        name = str(row.get(field) or "").strip()
        if name and match_player_key(name) == key:
            return True
    return False


def _gsis_ids_for_key(key: str) -> set[str]:
    ids: set[str] = set()
    for table, field in (
        ("player_week", "player_id"),
        ("player_reg", "player_id"),
        ("rosters", "gsis_id"),
    ):
        for row in _rows(_load_table(table)):
            if not _row_matches_key(row, key):
                continue
            gsis = str(row.get(field) or row.get("player_id") or row.get("gsis_id") or "").strip()
            if gsis:
                ids.add(gsis)
    return ids


def _pin_gsis_id(key: str, espn_id: str | None) -> str | None:
    mapped = _gsis_for_espn(espn_id)
    ids = _gsis_ids_for_key(key)
    if mapped:
        ids.add(mapped)
    if len(ids) > 1:
        raise LookupError("Player not found")
    if mapped:
        return mapped
    if len(ids) == 1:
        return next(iter(ids))
    return None


def _player_id_from_rows(rows: list[dict[str, Any]]) -> str | None:
    ids = {
        str(row.get("player_id") or "").strip()
        for row in rows
        if str(row.get("player_id") or "").strip()
    }
    if len(ids) == 1:
        return next(iter(ids))
    return None


def _gsis_from_reg(key: str) -> str | None:
    ids = {
        str(row.get("player_id") or "").strip()
        for row in _rows(_load_table("player_reg"))
        if _row_matches_key(row, key) and str(row.get("player_id") or "").strip()
    }
    if len(ids) == 1:
        return next(iter(ids))
    return None


def _roster_row(espn_id: str | None, gsis_id: str | None) -> dict[str, Any] | None:
    for row in _rows(_load_table("rosters")):
        if espn_id and str(row.get("espn_id") or "").strip() == espn_id:
            return row
        if gsis_id and str(row.get("gsis_id") or "").strip() == gsis_id:
            return row
    return None


def _player_week_rows(key: str, gsis_id: str | None) -> list[dict[str, Any]]:
    rows = _rows(_load_table("player_week"))
    if gsis_id:
        return [row for row in rows if str(row.get("player_id") or "").strip() == gsis_id]
    matched = [
        row
        for row in rows
        if match_player_key(str(row.get("player_display_name") or "")) == key
    ]
    ids = {
        str(row.get("player_id") or "").strip()
        for row in matched
        if str(row.get("player_id") or "").strip()
    }
    if len(ids) > 1:
        return []
    return matched


def _schedule_maps(*, previous: bool = False) -> tuple[dict[str, dict], dict[str, str]]:
    scores: dict[str, dict] = {}
    dates: dict[str, str] = {}
    for row in _rows(_load_table("schedules", previous=previous)):
        game_id = str(row.get("game_id") or "").strip()
        if not game_id:
            continue
        day = str(row.get("gameday") or row.get("date") or "")[:10]
        if day:
            dates[game_id] = day
        scores[game_id] = {
            "home_team": canonical_nfl_abbrev(str(row.get("home_team") or "")),
            "away_team": canonical_nfl_abbrev(str(row.get("away_team") or "")),
            "home_score": row.get("home_score"),
            "away_score": row.get("away_score"),
        }
    return scores, dates


def _enrich_weeks(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    scores, dates = _schedule_maps()
    prev_scores, prev_dates = _schedule_maps(previous=True)
    scores = {**prev_scores, **scores}
    dates = {**prev_dates, **dates}
    enriched = []
    for row in rows:
        item = dict(row)
        game_id = str(item.get("game_id") or "")
        if not item.get("date"):
            item["date"] = dates.get(game_id) or ""
        if str(item.get("home_away") or "").strip().lower() not in {"home", "away"}:
            item["home_away"] = _side(item, scores)
        if item.get("team"):
            item["team"] = canonical_nfl_abbrev(str(item.get("team")))
        if item.get("opponent_team"):
            item["opponent_team"] = canonical_nfl_abbrev(str(item.get("opponent_team")))
        enriched.append(item)
    return enriched


def _side(row: dict[str, Any], scores: dict[str, dict]) -> str | None:
    team = canonical_nfl_abbrev(str(row.get("team") or ""))
    game_id = str(row.get("game_id") or "")
    score = scores.get(game_id) if game_id else None
    if isinstance(score, dict) and team:
        if team == canonical_nfl_abbrev(str(score.get("home_team") or "")):
            return "home"
        if team == canonical_nfl_abbrev(str(score.get("away_team") or "")):
            return "away"
    parts = game_id.split("_")
    if len(parts) >= 4 and team:
        away, home = canonical_nfl_abbrev(parts[-2]), canonical_nfl_abbrev(parts[-1])
        if team == home:
            return "home"
        if team == away:
            return "away"
    return None


def _week_order(row: dict[str, Any]) -> tuple[int, int]:
    return int(row.get("season") or 0), int(row.get("week") or 0)


def _season_year(week_rows: list[dict[str, Any]], roster_row: dict | None) -> int:
    for row in week_rows:
        year = _int(row.get("season"))
        if year:
            return year
    if roster_row:
        year = _int(roster_row.get("season"))
        if year:
            return year
    for row in _rows(_load_table("player_reg")):
        year = _int(row.get("season"))
        if year:
            return year
    return date.today().year


def _season_card(
    group: str, rows: list[dict[str, Any]], label: str
) -> NflPlayerProfileSeason | None:
    line = season_line(group, rows, label)
    if line is None:
        return None
    return NflPlayerProfileSeason(**_stat_fields(line), label=label, gp=int(line["gp"]))


def _game(group: str, row: dict[str, Any], scores: dict[str, dict]) -> NflPlayerProfileGame:
    stats = game_line(group, row)
    game_id = str(row.get("game_id") or "")
    score = scores.get(game_id) if game_id else None
    team_score, opp_score, wl = _score_line(row, score if isinstance(score, dict) else None)
    home_away = str(row.get("home_away") or "").strip().lower() or None
    if home_away not in {"home", "away"}:
        home_away = None
    return NflPlayerProfileGame(
        date=str(row.get("date") or "")[:10],
        week=_int(row.get("week")),
        home_away=home_away,  # type: ignore[arg-type]
        opp=canonical_nfl_abbrev(str(row.get("opponent_team") or "")) or None,
        wl=wl,
        team_score=team_score,
        opp_score=opp_score,
        **_stat_fields(stats),
    )


def _score_line(
    row: dict[str, Any], score: dict | None
) -> tuple[int | None, int | None, str | None]:
    if not score:
        return None, None, None
    home_score = _int(score.get("home_score"))
    away_score = _int(score.get("away_score"))
    if home_score is None or away_score is None:
        return None, None, None
    team = canonical_nfl_abbrev(str(row.get("team") or ""))
    side = str(row.get("home_away") or "")
    if team and team == canonical_nfl_abbrev(str(score.get("home_team") or "")):
        team_score, opp_score = home_score, away_score
    elif team and team == canonical_nfl_abbrev(str(score.get("away_team") or "")):
        team_score, opp_score = away_score, home_score
    elif side == "home":
        team_score, opp_score = home_score, away_score
    elif side == "away":
        team_score, opp_score = away_score, home_score
    else:
        return None, None, None
    if team_score > opp_score:
        wl = "W"
    elif team_score < opp_score:
        wl = "L"
    else:
        wl = "T"
    return team_score, opp_score, wl


def _table_player_row(
    table: str, gsis_id: str | None, *, previous: bool
) -> dict[str, Any] | None:
    if not gsis_id:
        return None
    for row in _rows(_load_table(table, previous=previous)):
        if str(row.get("player_id") or "").strip() == gsis_id:
            return row
    return None


def _season_cache_rows(gsis_id: str | None, *, previous: bool) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for table in ("player_reg", "player_post"):
        row = _table_player_row(table, gsis_id, previous=previous)
        if row is not None:
            rows.append(row)
    return rows


def _seasons_tab(
    group: str,
    gsis_id: str | None,
    season_year: int,
    stats_payload: dict | None,
) -> list[NflPlayerProfileSeasonLine]:
    lines: list[NflPlayerProfileSeasonLine] = []
    cache_years: set[int] = set()
    current_rows = _season_cache_rows(gsis_id, previous=False)
    if current_rows:
        line = _cache_season_line(group, current_rows, str(season_year))
        if line is not None:
            line.advanced = cached_advanced(group, current_rows, line.gp)
            lines.append(line)
            cache_years.add(season_year)
    previous_rows = _season_cache_rows(gsis_id, previous=True)
    previous_year = season_year - 1
    if previous_rows:
        year = _int(previous_rows[0].get("season")) or previous_year
        line = _cache_season_line(group, previous_rows, str(year))
        if line is not None:
            line.advanced = cached_advanced(group, previous_rows, line.gp)
            lines.append(line)
            cache_years.add(year)
    if stats_payload is not None:
        espn_maps = _espn_season_maps(stats_payload)
        for line in _espn_seasons(group, stats_payload):
            year = _int(line.label)
            # ESPN fills any season year the cache did not supply.
            if year is not None and year in cache_years:
                continue
            if year is not None and year in espn_maps:
                line.advanced = espn_advanced(group, espn_maps[year]["maps"], line.gp)
            lines.append(line)
    lines.sort(key=lambda row: _int(row.label) or 0, reverse=True)
    return lines


def _cache_season_line(
    group: str, rows: list[dict[str, Any]], label: str
) -> NflPlayerProfileSeasonLine | None:
    line = season_line(group, rows, label)
    team_abbrev = next((_team_from_row(row) for row in rows if _team_from_row(row)), None)
    if line is None:
        gp = sum(_int(row.get("games")) or 0 for row in rows)
        if gp <= 0:
            return None
        return NflPlayerProfileSeasonLine(label=label, gp=gp, team_abbrev=team_abbrev)
    return NflPlayerProfileSeasonLine(
        **_stat_fields(line),
        label=label,
        gp=int(line["gp"]),
        team_abbrev=team_abbrev,
    )


def _team_from_row(row: dict[str, Any]) -> str | None:
    raw = row.get("recent_team") or row.get("team")
    text = canonical_nfl_abbrev(str(raw or ""))
    return text or None


def _espn_category(payload: dict, name: str) -> dict | None:
    categories = payload.get("categories") if isinstance(payload, dict) else None
    if not isinstance(categories, list):
        return None
    for category in categories:
        if isinstance(category, dict) and category.get("name") == name:
            return category
    return None


def _stat_map(names: Any, values: Any) -> dict[str, Any]:
    if not isinstance(names, list) or not isinstance(values, list):
        return {}
    return {
        str(name): values[i] if i < len(values) else None
        for i, name in enumerate(names)
    }


def _espn_season_maps(payload: dict) -> dict[int, dict[str, Any]]:
    grouped: dict[int, dict[str, Any]] = {}
    for category in payload.get("categories") or []:
        if not isinstance(category, dict):
            continue
        names = category.get("names")
        for row in category.get("statistics") or []:
            if not isinstance(row, dict):
                continue
            season = row.get("season") if isinstance(row.get("season"), dict) else {}
            year = _int(season.get("year"))
            if year is None:
                continue
            bucket = grouped.setdefault(
                year,
                {
                    "label": _text(season.get("displayName")) or str(year),
                    "team_abbrev": _ESPN_TEAM_ABBREV.get(str(row.get("teamId") or "")),
                    "maps": {},
                },
            )
            bucket["maps"][str(category.get("name") or "")] = _stat_map(names, row.get("stats"))
            if not bucket.get("team_abbrev"):
                bucket["team_abbrev"] = _ESPN_TEAM_ABBREV.get(str(row.get("teamId") or ""))
    return grouped


def _espn_seasons(group: str, payload: dict) -> list[NflPlayerProfileSeasonLine]:
    lines = []
    for year, bucket in _espn_season_maps(payload).items():
        stats = _espn_group_stats(group, bucket["maps"])
        if stats is None:
            continue
        gp = stats.pop("gp")
        lines.append(
            NflPlayerProfileSeasonLine(
                label=str(bucket.get("label") or year),
                team_abbrev=bucket.get("team_abbrev"),
                gp=gp,
                **stats,
            )
        )
    return lines


def _career(group: str, payload: dict) -> NflPlayerProfileCareer | None:
    maps: dict[str, dict[str, Any]] = {}
    for category in payload.get("categories") or []:
        if not isinstance(category, dict):
            continue
        maps[str(category.get("name") or "")] = _stat_map(
            category.get("names"), category.get("totals")
        )
    stats = _espn_group_stats(group, maps)
    if stats is None:
        return None
    gp = stats.pop("gp")
    return NflPlayerProfileCareer(gp=gp, **stats)


def _espn_group_stats(
    group: str, maps: dict[str, dict[str, Any]]
) -> dict[str, Any] | None:
    if group == "qb":
        return _espn_qb(maps)
    if group == "rb":
        return _espn_rb(maps)
    if group in {"wr", "te"}:
        return _espn_wr(maps)
    if group == "def":
        return _espn_def(maps)
    if group == "k":
        return _espn_k(maps)
    if group == "p":
        return _espn_p(maps)
    if group == "ret":
        return _espn_ret(maps)
    gp = _first_gp(maps)
    if gp is None:
        return None
    return {"gp": gp}


def _espn_qb(maps: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    passing = maps.get("passing") or {}
    rushing = maps.get("rushing") or {}
    gp = _int(passing.get("gamesPlayed")) or _int(rushing.get("gamesPlayed"))
    if gp is None:
        return None
    line: dict[str, Any] = {
        "gp": gp,
        "cmp": _num(passing.get("completions")),
        "att": _num(passing.get("passingAttempts")),
        "cmp_pct": _float(passing.get("completionPct")),
        "pass_yds": _num(passing.get("passingYards")),
        "pass_td": _num(passing.get("passingTouchdowns")),
        "ints": _num(passing.get("interceptions")),
        "rtg": _float(passing.get("QBRating")),
        "rush_att": None,
        "rush_yds": None,
        "rush_td": None,
    }
    carries = _float(rushing.get("rushingAttempts")) or 0.0
    if carries > 0:
        line["rush_att"] = _num(rushing.get("rushingAttempts"))
        line["rush_yds"] = _num(rushing.get("rushingYards"))
        line["rush_td"] = _num(rushing.get("rushingTouchdowns"))
    return line


def _espn_rb(maps: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    rushing = maps.get("rushing") or {}
    receiving = maps.get("receiving") or {}
    gp = _int(rushing.get("gamesPlayed")) or _int(receiving.get("gamesPlayed"))
    if gp is None:
        return None
    carries = _float(rushing.get("rushingAttempts")) or 0.0
    yards = _float(rushing.get("rushingYards")) or 0.0
    line: dict[str, Any] = {
        "gp": gp,
        "rush_att": _num(rushing.get("rushingAttempts")),
        "rush_yds": _num(rushing.get("rushingYards")),
        "avg": round(yards / carries, 1) if carries > 0 else None,
        "rush_td": _num(rushing.get("rushingTouchdowns")),
        "rec": None,
        "rec_yds": None,
        "rec_td": None,
    }
    targets = _float(receiving.get("receivingTargets")) or 0.0
    if targets > 0:
        line["rec"] = _num(receiving.get("receptions"))
        line["rec_yds"] = _num(receiving.get("receivingYards"))
        line["rec_td"] = _num(receiving.get("receivingTouchdowns"))
    return line


def _espn_wr(maps: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    receiving = maps.get("receiving") or {}
    rushing = maps.get("rushing") or {}
    gp = _int(receiving.get("gamesPlayed")) or _int(rushing.get("gamesPlayed"))
    if gp is None:
        return None
    rec = _float(receiving.get("receptions")) or 0.0
    yards = _float(receiving.get("receivingYards")) or 0.0
    line: dict[str, Any] = {
        "gp": gp,
        "rec": _num(receiving.get("receptions")),
        "tgt": _num(receiving.get("receivingTargets")),
        "rec_yds": _num(receiving.get("receivingYards")),
        "avg": round(yards / rec, 1) if rec > 0 else None,
        "rec_td": _num(receiving.get("receivingTouchdowns")),
        "rush_att": None,
        "rush_yds": None,
    }
    carries = _float(rushing.get("rushingAttempts")) or 0.0
    if carries > 0:
        line["rush_att"] = _num(rushing.get("rushingAttempts"))
        line["rush_yds"] = _num(rushing.get("rushingYards"))
    return line


def _espn_def(maps: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    defense = maps.get("defensive") or maps.get("defense") or {}
    gp = _int(defense.get("gamesPlayed"))
    if gp is None:
        return None
    solo = _num(defense.get("soloTackles"))
    ast = _num(defense.get("assistTackles"))
    comb = _num(defense.get("totalTackles"))
    if comb is None and solo is not None and ast is not None:
        comb = solo + ast
    return {
        "gp": gp,
        "tkl": solo,
        "ast": ast,
        "comb": comb,
        "sack": _num(defense.get("sacks")),
        "tfl": _num(defense.get("stuffs")),
        "pd": _num(defense.get("passesDefended")),
        "ints": _num(defense.get("interceptions")),
    }


def _espn_k(maps: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    kicking = maps.get("kicking") or {}
    gp = _int(kicking.get("gamesPlayed"))
    if gp is None:
        return None
    made, att = _made_attempted(kicking.get("fieldGoalsMade-fieldGoalAttempts"))
    return {
        "gp": gp,
        "fgm": made,
        "fga": att,
        "fg_pct": _float(kicking.get("fieldGoalPct")),
        "lng": _num(kicking.get("longFieldGoalMade")),
        "xpm": _num(kicking.get("extraPointsMade")),
        "xpa": _num(kicking.get("extraPointAttempts")),
        "pts": _num(kicking.get("totalKickingPoints")),
    }


def _espn_p(maps: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    punting = maps.get("punting") or {}
    gp = _int(punting.get("gamesPlayed"))
    if gp is None:
        return None
    return {
        "gp": gp,
        "punts": _num(punting.get("punts")),
        "punt_yds": _num(punting.get("puntYards")),
        "avg": _float(punting.get("grossAvgPuntYards")),
        "lng": _num(punting.get("longPunt")),
    }


def _espn_ret(maps: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    returning = maps.get("returning") or {}
    scoring = maps.get("scoring") or {}
    gp = _int(returning.get("gamesPlayed")) or _int(scoring.get("gamesPlayed"))
    if gp is None:
        return None
    kick_ret = _float(returning.get("kickReturns")) or 0.0
    punt_ret = _float(returning.get("puntReturns")) or 0.0
    yards = (_float(returning.get("kickReturnYards")) or 0.0) + (
        _float(returning.get("puntReturnYards")) or 0.0
    )
    tds = (_float(returning.get("kickReturnTouchdowns")) or 0.0) + (
        _float(returning.get("puntReturnTouchdowns")) or 0.0
    )
    if tds == 0:
        tds = _float(scoring.get("returnTouchdowns")) or 0.0
    return {
        "gp": gp,
        "ret": _count(kick_ret + punt_ret),
        "ret_yds": _count(yards),
        "ret_td": _count(tds),
    }


def _first_gp(maps: dict[str, dict[str, Any]]) -> int | None:
    for values in maps.values():
        gp = _int(values.get("gamesPlayed"))
        if gp is not None:
            return gp
    return None


def _match_next_game(team_abbrev: str, games: list[NflGame]) -> NflPlayerProfileNextGame | None:
    want = canonical_nfl_abbrev(team_abbrev)
    for game in games:
        if game.status not in _ACTIVE_GAME:
            continue
        away = canonical_nfl_abbrev(game.away.abbrev)
        home = canonical_nfl_abbrev(game.home.abbrev)
        if away == want:
            return NflPlayerProfileNextGame(
                opp=canonical_nfl_abbrev(game.home.abbrev) or game.home.abbrev,
                opp_name=game.home.name,
                home_away="away",
                status=game.status,  # type: ignore[arg-type]
            )
        if home == want:
            return NflPlayerProfileNextGame(
                opp=canonical_nfl_abbrev(game.away.abbrev) or game.away.abbrev,
                opp_name=game.away.name,
                home_away="home",
                status=game.status,  # type: ignore[arg-type]
            )
    return None


async def _next_game(team_abbrev: str | None) -> NflPlayerProfileNextGame | None:
    if not team_abbrev:
        return None
    try:
        today = await get_today_scoreboard()
        found = _match_next_game(team_abbrev, today.games)
        if found is not None:
            return found
        start = date.fromisoformat(slate_et_date())
        for offset in range(1, _NEXT_GAME_LOOKAHEAD_DAYS + 1):
            day = (start + timedelta(days=offset)).isoformat()
            board = await get_scoreboard_for_date(day)
            found = _match_next_game(team_abbrev, board.games)
            if found is not None:
                return found
    except Exception as exc:
        logger.warning("NFL next game lookup failed for %s: %s", team_abbrev, exc)
        return None
    return None


def _espn_entry(index: dict, key: str) -> dict | None:
    if key in index:
        return index[key]
    for name, entry in index.items():
        if not isinstance(entry, dict):
            continue
        entry_name = str(entry.get("name") or name)
        if match_player_key(entry_name) == key or norm_player_name(entry_name) == key:
            return entry
        if name == key or norm_player_name(name) == key:
            return entry
    return None


async def _espn_athlete(espn_id: str, *, stats: bool) -> dict | None:
    suffix = "/stats" if stats else ""
    ttl = CAREER_TTL_SECONDS if stats else BIO_TTL_SECONDS
    kind = "stats" if stats else "bio"
    try:
        payload = await get_json(
            f"espn:nfl:athlete:{kind}:{espn_id}",
            ESPN_ATHLETE_URL.format(id=espn_id) + suffix,
            ttl_seconds=ttl,
            timeout_seconds=ESPN_TIMEOUT_SECONDS,
            headers=_ESPN_HEADERS,
        )
    except Exception as exc:
        logger.warning("ESPN NFL athlete %s %s failed: %s", kind, espn_id, exc)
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
            f"espn:nfl:roster:{team_id}",
            ESPN_ROSTER_URL.format(team_id=team_id),
            ttl_seconds=ROSTER_OUTBOUND_TTL_SECONDS,
            timeout_seconds=ESPN_TIMEOUT_SECONDS,
            headers=_ESPN_HEADERS,
        )
    except Exception as exc:
        logger.warning("ESPN NFL roster %s failed: %s", team_id, exc)
        return None
    payload = payload if isinstance(payload, dict) else {}
    athletes = payload.get("athletes") if isinstance(payload, dict) else None
    if isinstance(athletes, list):
        for row in athletes:
            if isinstance(row, dict) and str(row.get("id") or "") == espn_id:
                return row
            if isinstance(row, dict):
                for item in row.get("items") or []:
                    if isinstance(item, dict) and str(item.get("id") or "") == espn_id:
                        return item
    for parsed in parse_roster_athletes(payload if isinstance(payload, dict) else {}):
        if parsed.player_id == espn_id:
            return {
                "id": parsed.player_id,
                "jersey": parsed.jersey,
                "position": {"abbreviation": parsed.position} if parsed.position else None,
            }
    return None


def _bio(
    bio_payload: dict,
    roster: dict | None,
    roster_row: dict | None,
    espn_entry: dict | None,
) -> NflPlayerProfileBio:
    athlete = bio_payload.get("athlete") if isinstance(bio_payload.get("athlete"), dict) else {}
    roster = roster or {}
    roster_row = roster_row or {}
    espn_entry = espn_entry or {}
    position = (
        _position(athlete)
        or _position(roster)
        or _text(espn_entry.get("position"))
        or _text(roster_row.get("position"))
    )
    jersey = (
        _text(athlete.get("jersey"))
        or _text(roster.get("jersey"))
        or _text(roster_row.get("jersey_number") or roster_row.get("jersey"))
    )
    birth = _birth_date(athlete.get("displayDOB")) or _iso_date(roster.get("dateOfBirth"))
    height = _height(athlete.get("displayHeight") or roster.get("displayHeight"))
    weight = _text(athlete.get("displayWeight") or roster.get("displayWeight"))
    years = _experience_years(roster, athlete)
    return NflPlayerProfileBio(
        position=position,
        jersey=jersey,
        birth_date=birth,
        age=_age(birth),
        height=height,
        weight=weight,
        experience_years=years,
    )


def _position_for(
    bio: NflPlayerProfileBio | None,
    espn_entry: dict | None,
    newest: dict | None,
    roster_row: dict | None,
) -> str | None:
    if bio and bio.position:
        return bio.position
    if espn_entry and espn_entry.get("position"):
        return str(espn_entry.get("position"))
    if roster_row and roster_row.get("position"):
        return str(roster_row.get("position"))
    if newest and newest.get("position"):
        return str(newest.get("position"))
    return None


def _name(
    bio_payload: dict | None,
    newest: dict | None,
    espn_entry: dict | None,
    key: str,
) -> str:
    if bio_payload:
        athlete = bio_payload.get("athlete")
        if isinstance(athlete, dict):
            name = _text(athlete.get("displayName"))
            if name:
                return name
    if espn_entry:
        name = _text(espn_entry.get("name"))
        if name:
            return name
    if newest:
        name = _text(newest.get("player_display_name"))
        if name:
            return name
    return key


def _team(
    bio_payload: dict | None,
    espn_entry: dict | None,
    newest: dict | None,
    roster_row: dict | None,
) -> tuple[str | None, str | None]:
    if bio_payload:
        athlete = bio_payload.get("athlete")
        team = athlete.get("team") if isinstance(athlete, dict) else None
        if isinstance(team, dict):
            abbrev = _text(team.get("abbreviation"))
            name = _text(team.get("shortDisplayName") or team.get("name"))
            if abbrev:
                return canonical_nfl_abbrev(abbrev) or abbrev.upper(), name
    if espn_entry:
        abbrev = _text(espn_entry.get("team_abbrev"))
        if abbrev:
            return canonical_nfl_abbrev(abbrev) or abbrev.upper(), None
    if newest:
        abbrev = _text(newest.get("team") or newest.get("recent_team"))
        if abbrev:
            return canonical_nfl_abbrev(abbrev) or abbrev.upper(), None
    if roster_row:
        abbrev = _text(roster_row.get("team") or roster_row.get("recent_team"))
        if abbrev:
            return canonical_nfl_abbrev(abbrev) or abbrev.upper(), None
    return None, None


def _hex_color(raw: object) -> str | None:
    text = str(raw or "").strip()
    if not text:
        return None
    value = text if text.startswith("#") else f"#{text}"
    digits = value[1:]
    if len(digits) == 6 and all(c in "0123456789abcdefABCDEF" for c in digits):
        return value
    return None


def _team_colors(bio_payload: dict | None) -> tuple[str | None, str | None]:
    athlete = bio_payload.get("athlete") if isinstance(bio_payload, dict) else None
    team = athlete.get("team") if isinstance(athlete, dict) else None
    if not isinstance(team, dict):
        return None, None
    return _hex_color(team.get("color")), _hex_color(team.get("alternateColor"))


def _stat_fields(line: dict[str, Any] | None) -> dict[str, Any]:
    if not line:
        return {}
    return {field: line.get(field) for field in _STAT_FIELDS if field in line}


def _split_fields(row: dict[str, Any]) -> dict[str, Any]:
    payload = {"label": str(row.get("label") or ""), "gp": int(row.get("gp") or 0)}
    payload.update(_stat_fields(row))
    return payload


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
    first, second, year = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    # ESPN NFL uses M/D/YYYY; a day-first value has a first number above 12.
    month, day = (second, first) if first > 12 else (first, second)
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


def _made_attempted(raw: Any) -> tuple[int | float | None, int | float | None]:
    text = str(raw or "")
    if "-" not in text:
        return None, None
    made, attempted = text.split("-", 1)
    return _num(made), _num(attempted)


def _num(raw: Any) -> int | float | None:
    value = _float(raw)
    if value is None:
        return None
    return _count(value)


def _count(value: float) -> int | float:
    if float(value).is_integer():
        return int(value)
    return value


def _int(raw: Any) -> int | None:
    value = _float(raw)
    if value is None:
        return None
    return int(value)


def _float(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    text = str(raw).replace(",", "").strip()
    if not text or text == "-":
        return None
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def _text(raw: Any) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None
