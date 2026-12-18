"""Windows over nightly game logs.

Form is the games before this tip's Eastern date. Counting stats are means.
Shooting percentages are summed makes over summed attempts. A player who
changed teams keeps every game in the window.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from app.domains.betting.basketball_advanced_stats import canonical_nba_abbrev


def competition_rank(
    values: list[tuple[str, float]],
    *,
    lower_is_better: bool,
) -> dict[str, int]:
    """1 is best. Tied values share a rank and the next rank skips."""
    ordered = sorted(values, key=lambda item: item[1], reverse=not lower_is_better)
    ranks: dict[str, int] = {}
    index = 0
    while index < len(ordered):
        tie_end = index + 1
        while tie_end < len(ordered) and ordered[tie_end][1] == ordered[index][1]:
            tie_end += 1
        for tied in range(index, tie_end):
            ranks[ordered[tied][0]] = index + 1
        index = tie_end
    return ranks


def played_before(rows: list[dict[str, Any]], before: date) -> list[dict[str, Any]]:
    """Newest-first rows whose game date is before ``before`` and who played."""
    kept: list[dict[str, Any]] = []
    for row in rows:
        played = _game_date(row)
        if played is None or played >= before:
            continue
        minutes = _num(row.get("MIN"))
        if minutes is None or minutes <= 0:
            continue
        kept.append(row)
    return kept


def average_line(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not rows:
        return None
    gp = len(rows)
    pts = _mean(rows, "PTS")
    reb = _mean(rows, "REB")
    ast = _mean(rows, "AST")
    fg3m = _mean(rows, "FG3M")
    pra = None if None in (pts, reb, ast) else round(pts + reb + ast, 1)
    return {
        "gp": gp,
        "min": _mean(rows, "MIN"),
        "pts": pts,
        "reb": reb,
        "ast": ast,
        "stl": _mean(rows, "STL"),
        "blk": _mean(rows, "BLK"),
        "tov": _mean(rows, "TOV"),
        "fg_pct": _ratio(rows, "FGM", "FGA"),
        "fg3m": fg3m,
        "fg3_pct": _ratio(rows, "FG3M", "FG3A"),
        "ft_pct": _ratio(rows, "FTM", "FTA"),
        "pra": pra,
    }


def window(rows: list[dict[str, Any]], *, before: date, limit: int) -> list[dict[str, Any]]:
    return played_before(rows, before)[:limit]


def span_days(rows: list[dict[str, Any]]) -> int | None:
    dates = [played for row in rows if (played := _game_date(row)) is not None]
    if len(dates) < 2:
        return 0 if dates else None
    return (max(dates) - min(dates)).days


def side_of(row: dict[str, Any]) -> str | None:
    matchup = str(row.get("MATCHUP") or "")
    if " vs" in matchup:
        return "home"
    if " @" in matchup:
        return "away"
    return None


def opponent_of(row: dict[str, Any]) -> str | None:
    matchup = str(row.get("MATCHUP") or "")
    for marker in (" vs. ", " vs ", " @ "):
        if marker in matchup:
            abbrev = matchup.split(marker, 1)[1].strip().split()[0]
            return canonical_nba_abbrev(abbrev) or None
    return None


def team_form(
    rows: list[dict[str, Any]], abbrev: str, *, before: date
) -> dict[str, str | None]:
    team = canonical_nba_abbrev(abbrev)
    mine = [
        row
        for row in played_before(rows, before)
        if canonical_nba_abbrev(str(row.get("TEAM_ABBREVIATION") or "")) == team
    ]
    return {
        "record": _wl(mine),
        "last_10": _wl(mine[:10]),
        "home": _wl([row for row in mine if side_of(row) == "home"]),
        "away": _wl([row for row in mine if side_of(row) == "away"]),
    }


def allowed_table(
    rows: list[dict[str, Any]], *, before: date
) -> dict[str, dict[str, float | int | None]]:
    """Opponent points, rebounds, assists, and threes allowed per game.

    Rank 1 allows the fewest. Teams that share a rate share a rank.
    """
    by_game: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        played = _game_date(row)
        game_id = str(row.get("GAME_ID") or "")
        abbrev = canonical_nba_abbrev(str(row.get("TEAM_ABBREVIATION") or ""))
        if not game_id or not abbrev or played is None or played >= before:
            continue
        by_game.setdefault(game_id, []).append(row)

    totals: dict[str, dict[str, float]] = {}
    games: dict[str, int] = {}
    for pair in by_game.values():
        if len(pair) != 2:
            continue
        for index, row in enumerate(pair):
            other = pair[1 - index]
            team = canonical_nba_abbrev(str(row.get("TEAM_ABBREVIATION") or ""))
            bucket = totals.setdefault(team, {"pts": 0.0, "reb": 0.0, "ast": 0.0, "fg3m": 0.0})
            for field, source in (
                ("pts", "PTS"),
                ("reb", "REB"),
                ("ast", "AST"),
                ("fg3m", "FG3M"),
            ):
                value = _num(other.get(source))
                if value is None:
                    value = 0.0
                bucket[field] += value
            games[team] = games.get(team, 0) + 1

    rates: dict[str, dict[str, float]] = {}
    for team, bucket in totals.items():
        count = games[team]
        rates[team] = {field: bucket[field] / count for field in bucket}

    ranked = {
        field: competition_rank(
            [(team, rate[field]) for team, rate in rates.items()],
            lower_is_better=True,
        )
        for field in ("pts", "reb", "ast", "fg3m")
    }
    table: dict[str, dict[str, float | int | None]] = {}
    for team, rate in rates.items():
        table[team] = {}
        for field in ("pts", "reb", "ast", "fg3m"):
            table[team][field] = round(rate[field], 1)
            table[team][f"{field}_rank"] = ranked[field][team]
    return table


def _wl(rows: list[dict[str, Any]]) -> str | None:
    if not rows:
        return None
    wins = sum(1 for row in rows if str(row.get("WL") or "").upper() == "W")
    losses = sum(1 for row in rows if str(row.get("WL") or "").upper() == "L")
    return f"{wins}-{losses}"


def _mean(rows: list[dict[str, Any]], field: str) -> float | None:
    total = 0.0
    for row in rows:
        value = _num(row.get(field))
        if value is None:
            return None
        total += value
    return round(total / len(rows), 1)


def _ratio(rows: list[dict[str, Any]], makes: str, attempts: str) -> float | None:
    made = 0.0
    tried = 0.0
    for row in rows:
        make = _num(row.get(makes))
        attempt = _num(row.get(attempts))
        if make is None or attempt is None:
            return None
        made += make
        tried += attempt
    if tried == 0:
        return None
    return round(made / tried * 100, 1)


def _game_date(row: dict[str, Any]) -> date | None:
    text = str(row.get("GAME_DATE") or "")[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _num(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if value == value else None
