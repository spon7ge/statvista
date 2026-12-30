"""MLB player profile from Stats API people, season, career, logs, and splits.

Season and L10 averages are computed from regular-season game logs. Career and
year-by-year lines come from Stats API totals, not from averaging season rates.
"""

from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any, Literal

import httpx

from app.domains.mlb.leaders import current_mlb_season_year
from app.domains.mlb.player_slug import (
    match_person_for_slug,
    player_slug,
    search_query_from_slug,
    slug_is_valid,
)
from app.domains.mlb.schemas_player_profile import (
    MlbPlayerAdvancedStats,
    MlbPlayerProfileBio,
    MlbPlayerProfileGame,
    MlbPlayerProfileResponse,
    MlbPlayerProfileSeason,
    MlbPlayerProfileSeasonLine,
    MlbPlayerProfileSplitGroup,
    MlbPlayerProfileSplitLine,
    MlbPlayerRoleSample,
    MlbPlayerStatFields,
)
from app.domains.mlb.team_colors import team_color
from app.domains.mlb.team_names import abbrev_from_team_name, canonical_mlb_abbrev
from app.providers.espn.mlb_roster import get_mlb_player_index, lookup_roster_player
from app.providers.mlb_stats.people import (
    STATS_BASE,
    STATS_TIMEOUT_SECONDS,
    MlbStatsRequestError,
)

logger = logging.getLogger(__name__)

_REGULAR = {"R"}
_POSTSEASON = {"F", "D", "L", "W"}
_COMPETITIVE = _REGULAR | _POSTSEASON
_HEIGHT_SPACE = re.compile(r"'\s+")

_SPLIT_LABELS_HITTING = {
    "h": ("Location", "Home"),
    "a": ("Location", "Away"),
    "vl": ("Platoon", "vs LHP"),
    "vr": ("Platoon", "vs RHP"),
    "d": ("Day/Night", "Day"),
    "n": ("Day/Night", "Night"),
}
_SPLIT_LABELS_PITCHING = {
    "h": ("Location", "Home"),
    "a": ("Location", "Away"),
    "vl": ("Platoon", "vs LHB"),
    "vr": ("Platoon", "vs RHB"),
    "d": ("Day/Night", "Day"),
    "n": ("Day/Night", "Night"),
}


class MlbStatsUnavailable(Exception):
    """Stats API is down and the player cannot be resolved."""


async def search_people(query: str) -> list[dict]:
    if not query or not query.strip():
        return []
    try:
        async with httpx.AsyncClient(timeout=STATS_TIMEOUT_SECONDS) as client:
            res = await client.get(
                f"{STATS_BASE}/people/search",
                params={"names": query.strip(), "sportIds": 1},
            )
            res.raise_for_status()
            people = res.json().get("people") or []
            return [row for row in people if isinstance(row, dict)]
    except Exception as exc:
        logger.warning("MLB people search failed for %r: %s", query, exc)
        raise MlbStatsRequestError(str(exc)) from exc


async def fetch_person(person_id: int) -> dict:
    try:
        async with httpx.AsyncClient(timeout=STATS_TIMEOUT_SECONDS) as client:
            res = await client.get(
                f"{STATS_BASE}/people/{person_id}",
                params={"hydrate": "currentTeam"},
            )
            res.raise_for_status()
            people = res.json().get("people") or []
            if not people or not isinstance(people[0], dict):
                raise MlbStatsRequestError("person payload missing")
            return people[0]
    except MlbStatsRequestError:
        raise
    except Exception as exc:
        logger.warning("MLB person %s failed: %s", person_id, exc)
        raise MlbStatsRequestError(str(exc)) from exc


async def fetch_player_stats(
    person_id: int,
    *,
    stats: str,
    group: str,
    season: int | None = None,
) -> list[dict]:
    params: dict[str, str | int] = {
        "stats": stats,
        "group": group,
        "sportId": 1,
    }
    if season is not None:
        params["season"] = season
    if stats == "statSplits":
        params["sitCodes"] = "h,a,vl,vr,d,n"
    try:
        async with httpx.AsyncClient(timeout=STATS_TIMEOUT_SECONDS) as client:
            res = await client.get(
                f"{STATS_BASE}/people/{person_id}/stats",
                params=params,
            )
            res.raise_for_status()
            payload = res.json()
    except Exception as exc:
        logger.warning(
            "MLB stats %s/%s failed for %s: %s", stats, group, person_id, exc
        )
        raise MlbStatsRequestError(str(exc)) from exc
    blocks = payload.get("stats") if isinstance(payload, dict) else None
    if not isinstance(blocks, list) or not blocks:
        return []
    splits = blocks[0].get("splits") if isinstance(blocks[0], dict) else None
    return [row for row in splits if isinstance(row, dict)] if isinstance(splits, list) else []


async def get_player_profile(slug: str) -> MlbPlayerProfileResponse:
    wanted = str(slug or "").strip()
    if not slug_is_valid(wanted):
        raise LookupError("Player not found")

    query = search_query_from_slug(wanted)
    try:
        people = await search_people(query)
        if wanted.endswith("-jr") and not people:
            people = await search_people(query.replace(" jr", ""))
        elif not wanted.endswith("-jr"):
            extra = await search_people(f"{query} jr")
            people = _merge_people(people, extra)
    except MlbStatsRequestError as exc:
        raise MlbStatsUnavailable("Player is temporarily unavailable") from exc

    person = match_person_for_slug(people, wanted)
    if person is None or person.get("id") is None:
        raise LookupError("Player not found")

    person_id = int(person["id"])
    season_year = current_mlb_season_year()

    bio_payload = None
    try:
        bio_payload = await fetch_person(person_id)
    except MlbStatsRequestError as exc:
        logger.warning("MLB person bio %s failed: %s", person_id, exc)

    source = bio_payload or person
    name = _text(source.get("fullName")) or _text(person.get("fullName")) or wanted
    position = _position(source) or _position(person)
    hitting_logs, pitching_logs = await _logs(person_id, season_year)
    role = _role(position, hitting_logs, pitching_logs)

    hitting = await _role_sample(
        person_id,
        season_year,
        group="hitting",
        logs=hitting_logs,
    )
    pitching = await _role_sample(
        person_id,
        season_year,
        group="pitching",
        logs=pitching_logs,
    )
    primary = pitching if role == "pitching" else hitting

    team_abbrev, team_name = _team(source)
    index = {}
    try:
        index = await get_mlb_player_index()
    except Exception as exc:
        logger.warning("MLB ESPN index unavailable: %s", exc)
    roster = lookup_roster_player(index, name) if index else None
    headshot = (roster or {}).get("headshot_url")
    if not headshot:
        headshot = (
            "https://img.mlbstatic.com/mlb-photos/image/upload/"
            f"w_213,q_auto:best/v1/people/{person_id}/headshot/67/current"
        )

    return MlbPlayerProfileResponse(
        name=name,
        slug=player_slug(name) or wanted,
        role=role,
        team_abbrev=team_abbrev,
        team_name=team_name,
        team_color=team_color(team_abbrev),
        team_alternate_color=None,
        headshot_url=headshot,
        bio=_bio(source, season_year),
        season=primary.season,
        career=primary.career,
        l10=primary.l10,
        seasons=primary.seasons,
        splits=primary.splits,
        games=primary.games,
        hitting=hitting if hitting.season or hitting.games or hitting.career else None,
        pitching=pitching if pitching.season or pitching.games or pitching.career else None,
    )


def _merge_people(left: list[dict], right: list[dict]) -> list[dict]:
    seen: set[int] = set()
    out: list[dict] = []
    for person in [*left, *right]:
        pid = person.get("id")
        if pid is None or int(pid) in seen:
            continue
        seen.add(int(pid))
        out.append(person)
    return out


async def _logs(
    person_id: int, season: int
) -> tuple[list[dict], list[dict]]:
    try:
        hitting = await fetch_player_stats(
            person_id, stats="gameLog", group="hitting", season=season
        )
        pitching = await fetch_player_stats(
            person_id, stats="gameLog", group="pitching", season=season
        )
    except MlbStatsRequestError as extra:
        raise MlbStatsUnavailable("Player is temporarily unavailable") from extra
    return hitting, pitching


async def _role_sample(
    person_id: int,
    season_year: int,
    *,
    group: Literal["hitting", "pitching"],
    logs: list[dict],
) -> MlbPlayerRoleSample:
    competitive = [row for row in logs if _game_type(row) in _COMPETITIVE]
    competitive.sort(key=lambda row: str(row.get("date") or ""), reverse=True)
    regular = [row for row in competitive if _game_type(row) in _REGULAR]
    season_line = _averages_from_logs(regular, group, label=str(season_year))
    l10_fields = _averages_from_logs(regular[:10], group, label=str(season_year))
    l10 = (
        MlbPlayerStatFields(**l10_fields.model_dump(exclude={"label"}))
        if l10_fields is not None
        else None
    )
    try:
        season_rows = await fetch_player_stats(
            person_id, stats="season", group=group, season=season_year
        )
        if season_rows:
            fields = _stat_fields(season_rows[0].get("stat") or {}, group)
            if fields is not None:
                season_line = MlbPlayerProfileSeason(
                    label=str(season_year), **fields.model_dump()
                )
    except MlbStatsRequestError as exc:
        logger.warning("MLB season %s %s failed: %s", group, person_id, exc)
    career = None
    seasons: list[MlbPlayerProfileSeasonLine] = []
    splits: list[MlbPlayerProfileSplitGroup] = []
    try:
        career_rows = await fetch_player_stats(person_id, stats="career", group=group)
        if career_rows:
            career = _stat_fields(career_rows[0].get("stat") or {}, group)
    except MlbStatsRequestError as exc:
        logger.warning("MLB career %s %s failed: %s", group, person_id, exc)
    try:
        year_rows = await fetch_player_stats(person_id, stats="yearByYear", group=group)
        seasons = _season_lines(year_rows, group)
    except MlbStatsRequestError as exc:
        logger.warning("MLB yearByYear %s %s failed: %s", group, person_id, exc)
    try:
        split_rows = await fetch_player_stats(
            person_id, stats="statSplits", group=group, season=season_year
        )
        splits = _splits_from_api(split_rows, group, season_line)
    except MlbStatsRequestError as exc:
        logger.warning("MLB splits %s %s failed: %s", group, person_id, exc)
    if not splits:
        splits = _splits_from_logs(regular, group, season_line)
    games = [_game(row, group) for row in competitive]
    return MlbPlayerRoleSample(
        season=season_line,
        career=career,
        l10=l10,
        seasons=seasons,
        splits=splits,
        games=games,
    )


def _role(
    position: str | None,
    hitting_logs: list[dict],
    pitching_logs: list[dict],
) -> Literal["hitting", "pitching", "two-way"]:
    hitting_gp = sum(1 for row in hitting_logs if _appeared_hitting(row))
    pitching_gp = sum(1 for row in pitching_logs if _appeared_pitching(row))
    pos = (position or "").upper()
    two_way_pos = pos in {"TWP", "Y", "DH/P"}
    if two_way_pos or (hitting_gp >= 10 and pitching_gp >= 5):
        if hitting_gp and pitching_gp:
            return "two-way"
    if pos == "P" or (pitching_gp and not hitting_gp):
        return "pitching"
    if pitching_gp and hitting_gp and pos == "P":
        return "two-way"
    return "hitting"


def _appeared_hitting(row: dict) -> bool:
    stat = row.get("stat") if isinstance(row.get("stat"), dict) else {}
    return (_int(stat.get("plateAppearances")) or 0) > 0 or (_int(stat.get("atBats")) or 0) > 0


def _appeared_pitching(row: dict) -> bool:
    stat = row.get("stat") if isinstance(row.get("stat"), dict) else {}
    ip = _ip_outs(stat.get("inningsPitched"))
    return (ip or 0) > 0 or (_int(stat.get("gamesPlayed")) or 0) > 0


def _game_type(row: dict) -> str:
    return str(row.get("gameType") or "R").upper()


def _averages_from_logs(
    rows: list[dict],
    group: Literal["hitting", "pitching"],
    *,
    label: str,
) -> MlbPlayerProfileSeason | None:
    if not rows:
        return None
    if group == "hitting":
        fields = _hitting_from_logs(rows)
    else:
        fields = _pitching_from_logs(rows)
    if fields is None:
        return None
    return MlbPlayerProfileSeason(label=label, **fields.model_dump())


def _hitting_from_logs(rows: list[dict]) -> MlbPlayerStatFields | None:
    gp = len(rows)
    ab = _sum_stat(rows, "atBats")
    hits = _sum_stat(rows, "hits")
    doubles = _sum_stat(rows, "doubles")
    triples = _sum_stat(rows, "triples")
    hr = _sum_stat(rows, "homeRuns")
    bb = _sum_stat(rows, "baseOnBalls")
    hbp = _sum_stat(rows, "hitByPitch")
    sf = _sum_stat(rows, "sacFlies")
    so = _sum_stat(rows, "strikeOuts")
    runs = _sum_stat(rows, "runs")
    rbi = _sum_stat(rows, "rbi")
    sb = _sum_stat(rows, "stolenBases")
    avg = _rate(hits, ab, 3)
    obp_den = (ab or 0) + (bb or 0) + (hbp or 0) + (sf or 0)
    obp = _rate((hits or 0) + (bb or 0) + (hbp or 0), obp_den, 3) if obp_den else None
    singles = None
    if hits is not None and doubles is not None and triples is not None and hr is not None:
        singles = hits - doubles - triples - hr
    tb = None
    if singles is not None:
        tb = singles + 2 * (doubles or 0) + 3 * (triples or 0) + 4 * (hr or 0)
    slg = _rate(tb, ab, 3)
    ops = round(obp + slg, 3) if obp is not None and slg is not None else None
    return MlbPlayerStatFields(
        gp=gp,
        avg=avg,
        obp=obp,
        slg=slg,
        ops=ops,
        hr=hr,
        rbi=rbi,
        sb=sb,
        r=runs,
        h=hits,
        ab=ab,
        bb=bb,
        so=so,
    )


def _pitching_from_logs(rows: list[dict]) -> MlbPlayerStatFields | None:
    gp = len(rows)
    outs = 0
    so = hits = er = bb = wins = losses = saves = gs = hr = 0
    for row in rows:
        stat = row.get("stat") if isinstance(row.get("stat"), dict) else {}
        ip_outs = _ip_outs(stat.get("inningsPitched"))
        if ip_outs is None:
            return None
        outs += ip_outs
        so += _int(stat.get("strikeOuts")) or 0
        hits += _int(stat.get("hits")) or 0
        er += _int(stat.get("earnedRuns")) or 0
        bb += _int(stat.get("baseOnBalls")) or 0
        wins += _int(stat.get("wins")) or 0
        losses += _int(stat.get("losses")) or 0
        saves += _int(stat.get("saves")) or 0
        gs += _int(stat.get("gamesStarted")) or 0
        hr += _int(stat.get("homeRuns")) or 0
    innings = outs / 3 if outs else 0
    era = round(er * 9 / innings, 2) if innings else None
    whip = round((hits + bb) / innings, 2) if innings else None
    k9 = round(so * 9 / innings, 2) if innings else None
    bb9 = round(bb * 9 / innings, 2) if innings else None
    return MlbPlayerStatFields(
        gp=gp,
        so=so,
        h=hits,
        bb=bb,
        hr=hr,
        era=era,
        whip=whip,
        ip=_outs_to_ip(outs),
        w=wins,
        l=losses,
        sv=saves,
        gs=gs,
        k9=k9,
        bb9=bb9,
    )


def _stat_fields(
    stat: dict[str, Any], group: Literal["hitting", "pitching"]
) -> MlbPlayerStatFields | None:
    gp = _int(stat.get("gamesPlayed"))
    if gp is None:
        return None
    if group == "hitting":
        return MlbPlayerStatFields(
            gp=gp,
            avg=_avg(stat.get("avg")),
            obp=_avg(stat.get("obp")),
            slg=_avg(stat.get("slg")),
            ops=_avg(stat.get("ops")),
            hr=_int(stat.get("homeRuns")),
            rbi=_int(stat.get("rbi")),
            sb=_int(stat.get("stolenBases")),
            r=_int(stat.get("runs")),
            h=_int(stat.get("hits")),
            ab=_int(stat.get("atBats")),
            bb=_int(stat.get("baseOnBalls")),
            so=_int(stat.get("strikeOuts")),
        )
    return MlbPlayerStatFields(
        gp=gp,
        so=_int(stat.get("strikeOuts")),
        h=_int(stat.get("hits")),
        bb=_int(stat.get("baseOnBalls")),
        hr=_int(stat.get("homeRuns")),
        era=_float(stat.get("era")),
        whip=_float(stat.get("whip")),
        ip=_text(stat.get("inningsPitched")),
        w=_int(stat.get("wins")),
        l=_int(stat.get("losses")),
        sv=_int(stat.get("saves")),
        gs=_int(stat.get("gamesStarted")),
        k9=_float(stat.get("strikeoutsPer9Inn")),
        bb9=_float(stat.get("walksPer9Inn")),
    )


def _season_lines(
    rows: list[dict], group: Literal["hitting", "pitching"]
) -> list[MlbPlayerProfileSeasonLine]:
    lines: list[MlbPlayerProfileSeasonLine] = []
    for row in rows:
        stat = row.get("stat") if isinstance(row.get("stat"), dict) else {}
        fields = _stat_fields(stat, group)
        if fields is None:
            continue
        team = row.get("team") if isinstance(row.get("team"), dict) else {}
        label = str(row.get("season") or "")
        lines.append(
            MlbPlayerProfileSeasonLine(
                label=label,
                team_abbrev=_abbrev_from_team(team),
                advanced=_advanced(stat, fields, group),
                **fields.model_dump(),
            )
        )
    lines.sort(key=lambda item: item.label, reverse=True)
    return lines


def _advanced(
    stat: dict[str, Any],
    fields: MlbPlayerStatFields,
    group: Literal["hitting", "pitching"],
) -> MlbPlayerAdvancedStats | None:
    if group == "hitting":
        iso = _avg(stat.get("iso"))
        if iso is None and fields.slg is not None and fields.avg is not None:
            iso = round(fields.slg - fields.avg, 3)
        babip = _avg(stat.get("babip"))
        pa = _int(stat.get("plateAppearances"))
        bb_pct = _pct(fields.bb, pa)
        k_pct = _pct(fields.so, pa)
        if all(value is None for value in (fields.ops, iso, babip, bb_pct, k_pct)):
            return None
        return MlbPlayerAdvancedStats(
            ops=fields.ops,
            iso=iso,
            babip=babip,
            bb_pct=bb_pct,
            k_pct=k_pct,
        )
    innings = _ip_to_float(fields.ip)
    hr9 = _float(stat.get("homeRunsPer9"))
    if hr9 is None and innings:
        hr9 = round((fields.hr or 0) * 9 / innings, 2)
    fip = _float(stat.get("fip"))
    return MlbPlayerAdvancedStats(
        fip=fip,
        k9=fields.k9,
        bb9=fields.bb9,
        hr9=hr9,
        whip=fields.whip,
    )


def _splits_from_api(
    rows: list[dict],
    group: Literal["hitting", "pitching"],
    season_line: MlbPlayerProfileSeason | None,
) -> list[MlbPlayerProfileSplitGroup]:
    labels = _SPLIT_LABELS_HITTING if group == "hitting" else _SPLIT_LABELS_PITCHING
    grouped: dict[str, list[MlbPlayerProfileSplitLine]] = {}
    if season_line is not None:
        grouped["Overall"] = [
            MlbPlayerProfileSplitLine(
                label=season_line.label,
                **season_line.model_dump(exclude={"label"}),
            )
        ]
    for row in rows:
        code = ""
        split = row.get("split")
        if isinstance(split, dict):
            code = str(split.get("code") or "")
        mapping = labels.get(code)
        if mapping is None:
            continue
        fields = _stat_fields(row.get("stat") or {}, group)
        if fields is None:
            continue
        title, label = mapping
        grouped.setdefault(title, []).append(
            MlbPlayerProfileSplitLine(label=label, **fields.model_dump())
        )
    order = ["Overall", "Location", "Platoon", "Day/Night"]
    return [
        MlbPlayerProfileSplitGroup(title=title, rows=grouped[title])
        for title in order
        if grouped.get(title)
    ]


def _splits_from_logs(
    rows: list[dict],
    group: Literal["hitting", "pitching"],
    season_line: MlbPlayerProfileSeason | None,
) -> list[MlbPlayerProfileSplitGroup]:
    if not rows:
        return []
    groups: list[MlbPlayerProfileSplitGroup] = []
    if season_line is not None:
        groups.append(
            MlbPlayerProfileSplitGroup(
                title="Overall",
                rows=[
                    MlbPlayerProfileSplitLine(
                        label=season_line.label,
                        **season_line.model_dump(exclude={"label"}),
                    )
                ],
            )
        )
    home = [row for row in rows if row.get("isHome") is True]
    away = [row for row in rows if row.get("isHome") is False]
    location_rows = []
    if home:
        fields = _averages_from_logs(home, group, label="Home")
        if fields:
            location_rows.append(
                MlbPlayerProfileSplitLine(
                    label="Home", **fields.model_dump(exclude={"label"})
                )
            )
    if away:
        fields = _averages_from_logs(away, group, label="Away")
        if fields:
            location_rows.append(
                MlbPlayerProfileSplitLine(
                    label="Away", **fields.model_dump(exclude={"label"})
                )
            )
    if location_rows:
        groups.append(MlbPlayerProfileSplitGroup(title="Location", rows=location_rows))
    return groups


def _game(row: dict, group: Literal["hitting", "pitching"]) -> MlbPlayerProfileGame:
    stat = row.get("stat") if isinstance(row.get("stat"), dict) else {}
    opponent = row.get("opponent") if isinstance(row.get("opponent"), dict) else {}
    home = row.get("isHome")
    win = row.get("isWin")
    game = MlbPlayerProfileGame(
        date=str(row.get("date") or "")[:10],
        home_away="home" if home is True else "away" if home is False else None,
        opp=_abbrev_from_team(opponent),
        wl="W" if win is True else "L" if win is False else None,
        ab=_int(stat.get("atBats")),
        r=_int(stat.get("runs")),
        h=_int(stat.get("hits")),
        hr=_int(stat.get("homeRuns")),
        rbi=_int(stat.get("rbi")),
        bb=_int(stat.get("baseOnBalls")),
        so=_int(stat.get("strikeOuts")),
        sb=_int(stat.get("stolenBases")),
        avg=_avg(stat.get("avg")),
        ip=_text(stat.get("inningsPitched")),
        er=_int(stat.get("earnedRuns")),
        era=_float(stat.get("era")),
        whip=_float(stat.get("whip")),
        pitches=_int(stat.get("numberOfPitches") or stat.get("pitchesThrown")),
    )
    if group == "hitting" and game.avg is None and game.h is not None and game.ab:
        game.avg = _rate(game.h, game.ab, 3)
    return game


def _bio(person: dict, season_year: int) -> MlbPlayerProfileBio:
    birth = _iso_date(person.get("birthDate"))
    weight = person.get("weight")
    weight_text = f"{int(weight)} lbs" if isinstance(weight, (int, float)) else _text(weight)
    return MlbPlayerProfileBio(
        position=_position(person),
        jersey=_text(person.get("primaryNumber")),
        birth_date=birth,
        age=_int(person.get("currentAge")) or _age(birth),
        height=_height(person.get("height")),
        weight=weight_text,
        experience_years=_experience(person.get("mlbDebutDate"), season_year),
    )


def _abbrev_from_team(team: dict) -> str | None:
    abbrev = canonical_mlb_abbrev(_text(team.get("abbreviation")))
    if abbrev:
        return abbrev
    return abbrev_from_team_name(
        _text(team.get("name") or team.get("teamName") or team.get("shortName"))
    )


def _team(person: dict) -> tuple[str | None, str | None]:
    team = person.get("currentTeam") if isinstance(person.get("currentTeam"), dict) else {}
    abbrev = _abbrev_from_team(team)
    full_name = _text(team.get("name") or team.get("teamName") or team.get("shortName"))
    name = full_name
    if name and name.lower().startswith("new york "):
        name = name.split()[-1]
    elif name:
        parts = name.split()
        name = parts[-1] if parts else name
    return abbrev, name


def _position(person: dict) -> str | None:
    position = person.get("primaryPosition")
    if isinstance(position, dict):
        return _text(position.get("abbreviation"))
    return _text(position)


def _experience(debut: Any, season_year: int) -> int | None:
    text = _iso_date(debut)
    if not text:
        return None
    year = int(text[:4])
    return max(season_year - year, 0)


def _height(raw: Any) -> str | None:
    text = _text(raw)
    if not text:
        return None
    return _HEIGHT_SPACE.sub("'", text)


def _age(birth: str | None, today: date | None = None) -> int | None:
    if not birth:
        return None
    born = date.fromisoformat(birth)
    now = today or date.today()
    years = now.year - born.year
    if (now.month, now.day) < (born.month, born.day):
        years -= 1
    return years


def _iso_date(raw: Any) -> str | None:
    text = str(raw or "")[:10]
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def _sum_stat(rows: list[dict], field: str) -> int | None:
    total = 0
    for row in rows:
        stat = row.get("stat") if isinstance(row.get("stat"), dict) else {}
        value = _int(stat.get(field))
        if value is None:
            value = 0
        total += value
    return total


def _rate(num: int | float | None, den: int | float | None, digits: int) -> float | None:
    if num is None or den is None or den <= 0:
        return None
    return round(float(num) / float(den), digits)


def _pct(num: int | None, den: int | None) -> float | None:
    if num is None or den is None or den <= 0:
        return None
    return round(num / den * 100, 1)


def _avg(raw: Any) -> float | None:
    if raw is None or raw == "":
        return None
    text = str(raw).strip()
    if text.startswith("."):
        text = f"0{text}"
    try:
        return round(float(text), 3)
    except ValueError:
        return None


def _ip_outs(raw: Any) -> int | None:
    text = _text(raw)
    if not text:
        return None
    try:
        if "." in text:
            whole, frac = text.split(".", 1)
            return int(whole) * 3 + int(frac or 0)
        return int(float(text) * 3)
    except ValueError:
        return None


def _ip_to_float(raw: str | None) -> float | None:
    outs = _ip_outs(raw)
    if outs is None:
        return None
    return outs / 3


def _outs_to_ip(outs: int) -> str:
    return f"{outs // 3}.{outs % 3}"


def _int(raw: Any) -> int | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        value = _float(raw)
        return int(value) if value is not None else None


def _float(raw: Any) -> float | None:
    if raw is None or raw == "":
        return None
    try:
        return float(str(raw).strip())
    except ValueError:
        return None


def _text(raw: Any) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None
