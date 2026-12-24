"""Current-season NFL player splits from cached regular-season weekly rows.

Each split row reuses the position season line. Conference and division follow
the opponent. Result needs cached schedule scores and is omitted without them.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from app.domains.nfl.kalshi_prediction import canonical_nfl_abbrev
from app.domains.nfl.player_stats import season_line

_MONTHS = {
    8: "August",
    9: "September",
    10: "October",
    11: "November",
    12: "December",
    1: "January",
    2: "February",
}
_MONTH_ORDER = (8, 9, 10, 11, 12, 1, 2)
_DIVISIONS: dict[str, frozenset[str]] = {
    "AFC East": frozenset({"BUF", "MIA", "NE", "NYJ"}),
    "AFC North": frozenset({"BAL", "CIN", "CLE", "PIT"}),
    "AFC South": frozenset({"HOU", "IND", "JAX", "TEN"}),
    "AFC West": frozenset({"DEN", "KC", "LV", "LAC"}),
    "NFC East": frozenset({"DAL", "NYG", "PHI", "WSH"}),
    "NFC North": frozenset({"CHI", "DET", "GB", "MIN"}),
    "NFC South": frozenset({"ATL", "CAR", "NO", "TB"}),
    "NFC West": frozenset({"ARI", "LAR", "SF", "SEA"}),
}
_AFC = frozenset().union(
    *(_DIVISIONS[name] for name in ("AFC East", "AFC North", "AFC South", "AFC West"))
)
_NFC = frozenset().union(
    *(_DIVISIONS[name] for name in ("NFC East", "NFC North", "NFC South", "NFC West"))
)


def season_splits(
    group: str, rows: list[dict], season: str, scores: dict[str, dict]
) -> list[dict]:
    games = [row for row in rows if _is_regular(row)]
    if not games:
        return []
    buckets: list[tuple[str, list[tuple[str, list[dict]]]]] = [
        ("Overall", [(season, games)]),
        (
            "Location",
            [
                ("Home", [row for row in games if _side(row, scores) == "home"]),
                ("Road", [row for row in games if _side(row, scores) == "away"]),
            ],
        ),
    ]
    if scores:
        buckets.append(
            (
                "Result",
                [
                    ("Wins", [row for row in games if _result(row, scores) == "W"]),
                    ("Losses", [row for row in games if _result(row, scores) == "L"]),
                ],
            )
        )
    buckets.extend(
        [
            ("Month", _month_buckets(games)),
            (
                "Conference",
                [
                    ("AFC", [row for row in games if _conference(row) == "AFC"]),
                    ("NFC", [row for row in games if _conference(row) == "NFC"]),
                ],
            ),
            (
                "Division",
                [
                    (name, [row for row in games if _division(row) == name])
                    for name in _DIVISIONS
                ],
            ),
            ("Opponent", _opponent_buckets(games)),
        ]
    )
    groups = []
    for title, items in buckets:
        split_rows = []
        for label, bucket in items:
            line = _split_row(group, bucket, label)
            if line is not None:
                split_rows.append(line)
        if split_rows:
            groups.append({"title": title, "rows": split_rows})
    return groups


def _split_row(group: str, rows: list[dict], label: str) -> dict[str, Any] | None:
    if not rows:
        return None
    line = season_line(group, rows, label)
    if line is None:
        return None
    return {"label": label, "gp": line["gp"], **line}


def _is_regular(row: dict) -> bool:
    return str(row.get("season_type") or "REG").upper() == "REG"


def _abbrev(value: object) -> str:
    return canonical_nfl_abbrev(str(value or ""))


def _opponent(row: dict) -> str:
    return _abbrev(row.get("opponent_team"))


def _team(row: dict) -> str:
    return _abbrev(row.get("team"))


def _side(row: dict, scores: dict[str, dict]) -> str | None:
    raw = str(row.get("home_away") or "").strip().lower()
    if raw in {"home", "away"}:
        return raw
    team = _team(row)
    game_id = str(row.get("game_id") or "")
    score = scores.get(game_id) if game_id else None
    if isinstance(score, dict) and team:
        if team == _abbrev(score.get("home_team")):
            return "home"
        if team == _abbrev(score.get("away_team")):
            return "away"
    away, home = _sides_from_game_id(game_id)
    if team and team == home:
        return "home"
    if team and team == away:
        return "away"
    return None


def _sides_from_game_id(game_id: str) -> tuple[str, str]:
    parts = game_id.split("_")
    if len(parts) < 4:
        return "", ""
    return _abbrev(parts[-2]), _abbrev(parts[-1])


def _result(row: dict, scores: dict[str, dict]) -> str | None:
    game_id = str(row.get("game_id") or "")
    score = scores.get(game_id)
    if not isinstance(score, dict):
        return None
    home_score = _as_int(score.get("home_score"))
    away_score = _as_int(score.get("away_score"))
    if home_score is None or away_score is None:
        return None
    team = _team(row)
    if team == _abbrev(score.get("home_team")):
        team_score, opp_score = home_score, away_score
    elif team == _abbrev(score.get("away_team")):
        team_score, opp_score = away_score, home_score
    else:
        side = _side(row, scores)
        if side == "home":
            team_score, opp_score = home_score, away_score
        elif side == "away":
            team_score, opp_score = away_score, home_score
        else:
            return None
    if team_score > opp_score:
        return "W"
    if team_score < opp_score:
        return "L"
    return None


def _month_buckets(rows: list[dict]) -> list[tuple[str, list[dict]]]:
    buckets: dict[int, list[dict]] = {month: [] for month in _MONTH_ORDER}
    for row in rows:
        played = _game_date(row)
        if played is None or played.month not in buckets:
            continue
        buckets[played.month].append(row)
    return [(_MONTHS[month], buckets[month]) for month in _MONTH_ORDER]


def _opponent_buckets(rows: list[dict]) -> list[tuple[str, list[dict]]]:
    buckets: dict[str, list[dict]] = {}
    for row in rows:
        opp = _opponent(row)
        if not opp:
            continue
        buckets.setdefault(opp, []).append(row)
    return [(opp, buckets[opp]) for opp in sorted(buckets)]


def _conference(row: dict) -> str | None:
    opp = _opponent(row)
    if opp in _AFC:
        return "AFC"
    if opp in _NFC:
        return "NFC"
    return None


def _division(row: dict) -> str | None:
    opp = _opponent(row)
    if not opp:
        return None
    for name, teams in _DIVISIONS.items():
        if opp in teams:
            return name
    return None


def _game_date(row: dict) -> date | None:
    text = str(row.get("date") or "")[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _as_int(value: object) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
