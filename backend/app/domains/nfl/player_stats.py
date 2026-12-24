"""Position groups and stat lines from nflverse player_week and player_reg rows.

Counting stats stay season totals. Rate stats (CMP%, RTG, rush/rec/punt AVG,
FG%) are computed from those totals. Dual-threat extras stay null unless the
sample's extra counting stat is above zero. Passer rating uses the shared
numeric helper.
"""

from __future__ import annotations

from typing import Any

from app.domains.nfl.passer_rating import passer_rating

_PLAYED_FIELDS = (
    "attempts",
    "carries",
    "targets",
    "def_tackles_solo",
    "def_tackle_assists",
    "def_sacks",
    "fg_att",
    "pat_att",
    "punt_attempts",
    "pt_att",
    "punt_returns",
    "kickoff_returns",
)

_GROUPS: dict[str, str] = {
    "QB": "qb",
    "RB": "rb",
    "FB": "rb",
    "HB": "rb",
    "WR": "wr",
    "TE": "te",
    "K": "k",
    "P": "p",
    "KR": "ret",
    "PR": "ret",
    "RS": "ret",
    "DL": "def",
    "LB": "def",
    "DB": "def",
    "CB": "def",
    "S": "def",
    "SAF": "def",
    "FS": "def",
    "SS": "def",
    "DE": "def",
    "DT": "def",
    "NT": "def",
    "ILB": "def",
    "MLB": "def",
    "OLB": "def",
    "EDGE": "def",
    "NB": "def",
}


def position_group(position: str | None) -> str:
    if position is None:
        return "other"
    key = str(position).strip().upper()
    if not key:
        return "other"
    return _GROUPS.get(key, "other")


def played(row: dict) -> bool:
    return any(_as_float(row.get(field)) > 0 for field in _PLAYED_FIELDS)


def season_line(group: str, rows: list[dict], label: str) -> dict | None:
    if not rows or group == "other":
        return None
    stats = _stat_line(group, rows)
    if stats is None:
        return None
    return {"label": label, "gp": _gp(rows), **stats}


def game_line(group: str, row: dict) -> dict:
    stats = _stat_line(group, [row])
    if stats is None:
        return {"gp": 1}
    return stats


def _stat_line(group: str, rows: list[dict]) -> dict[str, Any] | None:
    if group == "qb":
        return _qb_line(rows)
    if group == "rb":
        return _rb_line(rows)
    if group in {"wr", "te"}:
        return _wr_line(rows)
    if group == "def":
        return _def_line(rows)
    if group == "k":
        return _k_line(rows)
    if group == "p":
        return _p_line(rows)
    if group == "ret":
        return _ret_line(rows)
    return None


def _qb_line(rows: list[dict]) -> dict[str, Any]:
    completions = _sum(rows, "completions")
    attempts = _sum(rows, "attempts")
    yards = _sum(rows, "passing_yards")
    tds = _sum(rows, "passing_tds")
    ints = _sum(rows, "passing_interceptions")
    carries = _sum(rows, "carries")
    line: dict[str, Any] = {
        "cmp": _count(completions),
        "att": _count(attempts),
        "cmp_pct": _pct(completions, attempts),
        "pass_yds": _count(yards),
        "pass_td": _count(tds),
        "ints": _count(ints),
        "rtg": _rtg(completions, attempts, yards, tds, ints),
        "rush_att": None,
        "rush_yds": None,
        "rush_td": None,
    }
    if carries > 0:
        line["rush_att"] = _count(carries)
        line["rush_yds"] = _count(_sum(rows, "rushing_yards"))
        line["rush_td"] = _count(_sum(rows, "rushing_tds"))
    return line


def _rb_line(rows: list[dict]) -> dict[str, Any]:
    carries = _sum(rows, "carries")
    yards = _sum(rows, "rushing_yards")
    targets = _sum(rows, "targets")
    line: dict[str, Any] = {
        "rush_att": _count(carries),
        "rush_yds": _count(yards),
        "avg": _avg(yards, carries),
        "rush_td": _count(_sum(rows, "rushing_tds")),
        "rec": None,
        "rec_yds": None,
        "rec_td": None,
    }
    if targets > 0:
        line["rec"] = _count(_sum(rows, "receptions"))
        line["rec_yds"] = _count(_sum(rows, "receiving_yards"))
        line["rec_td"] = _count(_sum(rows, "receiving_tds"))
    return line


def _wr_line(rows: list[dict]) -> dict[str, Any]:
    receptions = _sum(rows, "receptions")
    yards = _sum(rows, "receiving_yards")
    carries = _sum(rows, "carries")
    line: dict[str, Any] = {
        "rec": _count(receptions),
        "tgt": _count(_sum(rows, "targets")),
        "rec_yds": _count(yards),
        "avg": _avg(yards, receptions),
        "rec_td": _count(_sum(rows, "receiving_tds")),
        "rush_att": None,
        "rush_yds": None,
    }
    if carries > 0:
        line["rush_att"] = _count(carries)
        line["rush_yds"] = _count(_sum(rows, "rushing_yards"))
    return line


def _def_line(rows: list[dict]) -> dict[str, Any]:
    solo = _sum(rows, "def_tackles_solo")
    assists = _sum(rows, "def_tackle_assists")
    return {
        "tkl": _count(solo),
        "ast": _count(assists),
        "comb": _count(solo + assists),
        "sack": _count(_sum(rows, "def_sacks")),
        "tfl": _count(_sum(rows, "def_tackles_for_loss")),
        "pd": _count(_sum(rows, "def_pass_defended")),
        "ints": _count(_sum(rows, "def_interceptions")),
    }


def _k_line(rows: list[dict]) -> dict[str, Any]:
    made = _sum(rows, "fg_made")
    att = _sum(rows, "fg_att")
    pats = _sum(rows, "pat_made")
    return {
        "fgm": _count(made),
        "fga": _count(att),
        "fg_pct": _pct(made, att),
        "lng": _max_count(rows, "fg_long"),
        "xpm": _count(pats),
        "xpa": _count(_sum(rows, "pat_att")),
        "pts": _count(made * 3 + pats),
    }


def _p_line(rows: list[dict]) -> dict[str, Any]:
    punts = _sum_any(rows, "pt_att", "punt_attempts")
    yards = _sum_any(rows, "pt_yards", "punt_yards")
    return {
        "punts": _count(punts),
        "punt_yds": _count(yards),
        "avg": _avg(yards, punts),
        "lng": _max_count_any(rows, "pt_long", "punt_long"),
    }


def _ret_line(rows: list[dict]) -> dict[str, Any]:
    returns = _sum(rows, "punt_returns") + _sum(rows, "kickoff_returns")
    yards = _sum(rows, "punt_return_yards") + _sum(rows, "kickoff_return_yards")
    return {
        "ret": _count(returns),
        "ret_yds": _count(yards),
        "ret_td": _count(_sum(rows, "special_teams_tds")),
    }


def _gp(rows: list[dict]) -> int:
    games = [_as_int(row.get("games")) for row in rows]
    if any(game is not None for game in games):
        return sum(game or 0 for game in games)
    return len(rows)


def _rtg(
    completions: float,
    attempts: float,
    yards: float,
    touchdowns: float,
    interceptions: float,
) -> float | None:
    rating = passer_rating(completions, attempts, yards, touchdowns, interceptions)
    if rating is None:
        return None
    return round(rating, 1)


def _sum(rows: list[dict], field: str) -> float:
    return sum(_as_float(row.get(field)) for row in rows)


def _sum_any(rows: list[dict], *fields: str) -> float:
    total = 0.0
    for row in rows:
        total += _first_float(row, fields)
    return total


def _max_count(rows: list[dict], field: str) -> int | float | None:
    values = [_as_float_or_none(row.get(field)) for row in rows]
    known = [value for value in values if value is not None]
    if not known:
        return None
    return _count(max(known))


def _max_count_any(rows: list[dict], *fields: str) -> int | float | None:
    known: list[float] = []
    for row in rows:
        value = _first_float_or_none(row, fields)
        if value is not None:
            known.append(value)
    if not known:
        return None
    return _count(max(known))


def _first_float(row: dict, fields: tuple[str, ...]) -> float:
    value = _first_float_or_none(row, fields)
    return 0.0 if value is None else value


def _first_float_or_none(row: dict, fields: tuple[str, ...]) -> float | None:
    for field in fields:
        value = _as_float_or_none(row.get(field))
        if value is not None:
            return value
    return None


def _pct(numer: float, denom: float) -> float | None:
    if denom <= 0:
        return None
    return round(numer / denom * 100, 1)


def _avg(numer: float, denom: float) -> float | None:
    if denom <= 0:
        return None
    return round(numer / denom, 1)


def _count(value: float) -> int | float:
    if float(value).is_integer():
        return int(value)
    return value


def _as_int(value: Any) -> int | None:
    number = _as_float_or_none(value)
    if number is None:
        return None
    return int(number)


def _as_float(value: Any) -> float:
    number = _as_float_or_none(value)
    return 0.0 if number is None else number


def _as_float_or_none(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number
