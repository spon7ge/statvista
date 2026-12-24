"""Current-season NBA player splits from cached regular-season game logs.

Percentages come from summed makes and attempts. Days rest is the gap
between a player's games, minus one. The first game of the season is 3+.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from app.domains.betting.season_log_aggregates import opponent_of, side_of
from app.domains.nba.game_players import _float
from app.domains.nba.schemas_player_profile import (
    PlayerProfileSplitGroup,
    PlayerProfileSplitLine,
)

_MONTHS = {
    10: "October",
    11: "November",
    12: "December",
    1: "January",
    2: "February",
    3: "March",
    4: "April",
    5: "May",
    6: "June",
}
_MONTH_ORDER = (10, 11, 12, 1, 2, 3, 4, 5, 6)
_EASTERN = {
    "ATL",
    "BOS",
    "BKN",
    "CHA",
    "CHI",
    "CLE",
    "DET",
    "IND",
    "MIA",
    "MIL",
    "NYK",
    "ORL",
    "PHI",
    "TOR",
    "WAS",
}
_WESTERN = {
    "DAL",
    "DEN",
    "GSW",
    "HOU",
    "LAC",
    "LAL",
    "MEM",
    "MIN",
    "NOP",
    "OKC",
    "PHX",
    "POR",
    "SAC",
    "SAS",
    "UTA",
}
_DIVISIONS = {
    "Atlantic": {"BOS", "BKN", "NYK", "PHI", "TOR"},
    "Central": {"CHI", "CLE", "DET", "IND", "MIL"},
    "Southeast": {"ATL", "CHA", "MIA", "ORL", "WAS"},
    "Northwest": {"DEN", "MIN", "OKC", "POR", "UTA"},
    "Pacific": {"GSW", "LAC", "LAL", "PHX", "SAC"},
    "Southwest": {"DAL", "HOU", "MEM", "NOP", "SAS"},
}
_REST_LABELS = ("0", "1", "2", "3+")


def season_splits(
    rows: list[dict[str, Any]], season: str
) -> list[PlayerProfileSplitGroup]:
    games = [row for row in rows if row.get("SEASON_TYPE") == "Regular Season"]
    if not games:
        return []
    groups = [
        _group("Overall", [(season, games)]),
        _group(
            "Location",
            [
                ("Home", [row for row in games if side_of(row) == "home"]),
                ("Road", [row for row in games if side_of(row) == "away"]),
            ],
        ),
        _group(
            "Result",
            [
                ("Wins", [row for row in games if str(row.get("WL") or "").upper() == "W"]),
                ("Losses", [row for row in games if str(row.get("WL") or "").upper() == "L"]),
            ],
        ),
        _group("Days Rest", _rest_buckets(games)),
        _group("Month", _month_buckets(games)),
        _group(
            "Conference",
            [
                ("Eastern", [row for row in games if _conference(row) == "Eastern"]),
                ("Western", [row for row in games if _conference(row) == "Western"]),
            ],
        ),
        _group(
            "Division",
            [
                (name, [row for row in games if _division(row) == name])
                for name in _DIVISIONS
            ],
        ),
        _group("Opponent", _opponent_buckets(games)),
    ]
    return [group for group in groups if group.rows]


def _group(
    title: str, buckets: list[tuple[str, list[dict[str, Any]]]]
) -> PlayerProfileSplitGroup:
    rows = []
    for label, bucket in buckets:
        line = _line(label, bucket)
        if line is not None:
            rows.append(line)
    return PlayerProfileSplitGroup(title=title, rows=rows)


def _line(label: str, rows: list[dict[str, Any]]) -> PlayerProfileSplitLine | None:
    if not rows:
        return None
    pts = _sum(rows, "PTS")
    fga = _sum(rows, "FGA")
    fta = _sum(rows, "FTA")
    return PlayerProfileSplitLine(
        label=label,
        gp=len(rows),
        mpg=_mean(rows, "MIN"),
        ppg=_mean(rows, "PTS"),
        rpg=_mean(rows, "REB"),
        apg=_mean(rows, "AST"),
        spg=_mean(rows, "STL"),
        bpg=_mean(rows, "BLK"),
        fgm=_mean(rows, "FGM"),
        fga=_mean(rows, "FGA"),
        fg_pct=_ratio(rows, "FGM", "FGA"),
        fg3m=_mean(rows, "FG3M"),
        fg3a=_mean(rows, "FG3A"),
        fg3_pct=_ratio(rows, "FG3M", "FG3A"),
        ftm=_mean(rows, "FTM"),
        fta=_mean(rows, "FTA"),
        ft_pct=_ratio(rows, "FTM", "FTA"),
        ts_pct=_ts_pct(pts, fga, fta),
        oreb=_mean(rows, "OREB"),
        dreb=_mean(rows, "DREB"),
        tov=_mean(rows, "TOV"),
        pf=_mean(rows, "PF"),
    )


def _rest_buckets(
    rows: list[dict[str, Any]],
) -> list[tuple[str, list[dict[str, Any]]]]:
    dated = [(played, row) for row in rows if (played := _game_date(row)) is not None]
    dated.sort(key=lambda item: item[0])
    buckets: dict[str, list[dict[str, Any]]] = {label: [] for label in _REST_LABELS}
    previous: date | None = None
    for played, row in dated:
        if previous is None:
            buckets["3+"].append(row)
        else:
            rest = (played - previous).days - 1
            buckets["3+" if rest >= 3 else str(max(rest, 0))].append(row)
        previous = played
    return [(label, buckets[label]) for label in _REST_LABELS]


def _month_buckets(
    rows: list[dict[str, Any]],
) -> list[tuple[str, list[dict[str, Any]]]]:
    buckets: dict[int, list[dict[str, Any]]] = {month: [] for month in _MONTH_ORDER}
    for row in rows:
        played = _game_date(row)
        if played is None or played.month not in buckets:
            continue
        buckets[played.month].append(row)
    return [(_MONTHS[month], buckets[month]) for month in _MONTH_ORDER]


def _opponent_buckets(
    rows: list[dict[str, Any]],
) -> list[tuple[str, list[dict[str, Any]]]]:
    buckets: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        opp = opponent_of(row)
        if not opp:
            continue
        buckets.setdefault(opp, []).append(row)
    return [(opp, buckets[opp]) for opp in sorted(buckets)]


def _conference(row: dict[str, Any]) -> str | None:
    opp = opponent_of(row)
    if opp in _EASTERN:
        return "Eastern"
    if opp in _WESTERN:
        return "Western"
    return None


def _division(row: dict[str, Any]) -> str | None:
    opp = opponent_of(row)
    if not opp:
        return None
    for name, teams in _DIVISIONS.items():
        if opp in teams:
            return name
    return None


def _game_date(row: dict[str, Any]) -> date | None:
    text = str(row.get("GAME_DATE") or "")[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _mean(rows: list[dict[str, Any]], field: str) -> float | None:
    total = 0.0
    for row in rows:
        value = _float(row.get(field))
        if value is None:
            return None
        total += value
    return round(total / len(rows), 1)


def _sum(rows: list[dict[str, Any]], field: str) -> float | None:
    total = 0.0
    for row in rows:
        value = _float(row.get(field))
        if value is None:
            return None
        total += value
    return total


def _ratio(rows: list[dict[str, Any]], makes: str, attempts: str) -> float | None:
    made = _sum(rows, makes)
    tried = _sum(rows, attempts)
    if made is None or tried is None or tried == 0:
        return None
    return round(made / tried * 100, 1)


def _ts_pct(pts: float | None, fga: float | None, fta: float | None) -> float | None:
    if pts is None or fga is None or fta is None:
        return None
    denom = 2 * (fga + 0.44 * fta)
    if denom <= 0:
        return None
    return round(pts / denom * 100, 1)
