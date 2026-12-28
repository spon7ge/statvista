"""Advanced NFL season stats from nflverse cache rows or ESPN season stats."""

from __future__ import annotations

import math
from typing import Any

from app.domains.nfl.schemas_player_profile import NflPlayerAdvancedStats

# Normalized field -> (nflverse field, ESPN category, ESPN field)
_FIELDS: dict[str, tuple[str, str, str]] = {
    "pass_att": ("attempts", "passing", "passingAttempts"),
    "pass_yds": ("passing_yards", "passing", "passingYards"),
    "pass_td": ("passing_tds", "passing", "passingTouchdowns"),
    "pass_int": ("passing_interceptions", "passing", "interceptions"),
    "sacks_taken": ("sacks_suffered", "passing", "sacks"),
    "carries": ("carries", "rushing", "rushingAttempts"),
    "rush_yds": ("rushing_yards", "rushing", "rushingYards"),
    "rec": ("receptions", "receiving", "receptions"),
    "targets": ("targets", "receiving", "receivingTargets"),
    "rec_yds": ("receiving_yards", "receiving", "receivingYards"),
    "rec_td": ("receiving_tds", "receiving", "receivingTouchdowns"),
    "tackles": ("", "defensive", "totalTackles"),
    "def_sacks": ("def_sacks", "defensive", "sacks"),
    "forced_fumbles": ("def_fumbles_forced", "defensive", "fumblesForced"),
    "interception_yds": ("def_interception_yards", "defensive", "interceptionYards"),
    "fgm": ("fg_made", "", ""),
    "xpm": ("pat_made", "kicking", "extraPointsMade"),
    "xpa": ("pat_att", "kicking", "extraPointAttempts"),
    "punts": ("pt_att", "punting", "punts"),
    "punt_net_yds": ("pt_net_yards", "", ""),
    "punt_inside20": ("pt_inside_20", "punting", "puntsInside20"),
    "punt_returns": ("punt_returns", "returning", "puntReturns"),
    "kick_returns": ("kickoff_returns", "returning", "kickReturns"),
    "punt_return_yds": ("punt_return_yards", "returning", "puntReturnYards"),
    "kick_return_yds": ("kickoff_return_yards", "returning", "kickReturnYards"),
}


def _num(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        value = float(str(raw).replace(",", "").strip())
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _add(*values: float | None) -> float | None:
    known = [value for value in values if value is not None]
    return sum(known) if known else None


def _ratio(
    numerator: float | None, denominator: float | None, scale: float = 1.0
) -> float | None:
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return round(numerator / denominator * scale, 1)


def _sum(rows: list[dict[str, Any]], field: str) -> float | None:
    return _add(*(_num(row.get(field)) for row in rows))


def _weighted(
    rows: list[dict[str, Any]], field: str, weight: str
) -> float | None:
    total = 0.0
    weights = 0.0
    for row in rows:
        value = _num(row.get(field))
        w = _num(row.get(weight))
        if value is not None and w is not None and w > 0:
            total += value * w
            weights += w
    return total / weights if weights > 0 else None


def _pair(raw: Any) -> tuple[float | None, float | None]:
    text = str(raw or "")
    if "-" not in text:
        return None, None
    made, attempted = text.split("-", 1)
    return _num(made), _num(attempted)


def cached_advanced(
    group: str, rows: list[dict[str, Any]], gp: int
) -> NflPlayerAdvancedStats | None:
    values = {
        name: _sum(rows, source)
        for name, (source, _category, _field) in _FIELDS.items()
        if source
    }
    if values.get("punts") is None:
        values["punts"] = _sum(rows, "punt_attempts")
    values["tackles"] = _add(
        _sum(rows, "def_tackles_solo"), _sum(rows, "def_tackle_assists")
    )
    values["fumbles_lost"] = _sum(rows, "fumbles_lost_total")
    values["fumble_recoveries"] = _add(
        _sum(rows, "fumble_recovery_own"), _sum(rows, "fumble_recovery_opp")
    )
    values["long_fgm"] = _add(_sum(rows, "fg_made_50_59"), _sum(rows, "fg_made_60_"))
    long_made = values["long_fgm"]
    long_missed = _add(_sum(rows, "fg_missed_50_59"), _sum(rows, "fg_missed_60_"))
    values["long_fga"] = _add(long_made, long_missed)
    values["return_td"] = _sum(rows, "special_teams_tds")
    values["net_punt_avg"] = _ratio(values.get("punt_net_yds"), values.get("punts"))
    values["target_share"] = _weighted(rows, "target_share", "games")
    if values["target_share"] is not None:
        values["target_share"] *= 100

    epa_fields = {
        "qb": ("passing_epa",),
        "rb": ("rushing_epa", "receiving_epa"),
        "wr": ("receiving_epa", "rushing_epa"),
        "te": ("receiving_epa", "rushing_epa"),
    }.get(group, ())
    values["epa"] = _add(*(_sum(rows, field) for field in epa_fields))
    values["cpoe"] = _weighted(rows, "passing_cpoe", "attempts")
    return _advanced(group, values, gp)


def espn_advanced(
    group: str, maps: dict[str, dict[str, Any]], gp: int
) -> NflPlayerAdvancedStats | None:
    values: dict[str, float | None] = {}
    for name, (_source, category, field) in _FIELDS.items():
        if not category:
            continue
        data = maps.get(category) or {}
        if category == "defensive" and not data:
            data = maps.get("defense") or {}
        values[name] = _num(data.get(field))

    rushing = maps.get("rushing") or {}
    receiving = maps.get("receiving") or {}
    defense = maps.get("defensive") or maps.get("defense") or {}
    kicking = maps.get("kicking") or {}
    punting = maps.get("punting") or {}
    returning = maps.get("returning") or {}

    values["fumbles_lost"] = _add(
        _num(rushing.get("rushingFumblesLost")),
        _num(receiving.get("receivingFumblesLost")),
    )
    values["fumble_recoveries"] = _num(defense.get("fumblesRecovered"))
    values["fgm"], _ = _pair(kicking.get("fieldGoalsMade-fieldGoalAttempts"))
    values["long_fgm"], values["long_fga"] = _pair(
        kicking.get("fieldGoalsMade50-fieldGoalAttempts50")
    )
    values["net_punt_avg"] = _num(punting.get("netAvgPuntYards"))
    values["return_td"] = _add(
        _num(returning.get("puntReturnTouchdowns")),
        _num(returning.get("kickReturnTouchdowns")),
    )
    return _advanced(group, values, gp)


def _rounded(value: float | None) -> float | None:
    return round(value, 1) if value is not None else None


def _advanced(
    group: str, v: dict[str, float | None], gp: int
) -> NflPlayerAdvancedStats | None:
    games = float(gp)
    result: dict[str, float | None]
    if group == "qb":
        attempts = v.get("pass_att")
        sacks = v.get("sacks_taken")
        dropbacks = attempts + sacks if attempts is not None and sacks is not None else None
        result = {
            "pass_yards_per_att": _ratio(v.get("pass_yds"), attempts),
            "pass_td_pct": _ratio(v.get("pass_td"), attempts, 100),
            "pass_int_pct": _ratio(v.get("pass_int"), attempts, 100),
            "sack_pct": _ratio(sacks, dropbacks, 100),
            "pass_yards_per_game": _ratio(v.get("pass_yds"), games),
            "epa": _rounded(v.get("epa")),
            "cpoe": _rounded(v.get("cpoe")),
        }
    elif group == "rb":
        touches = _add(v.get("carries"), v.get("rec"))
        yards = _add(v.get("rush_yds"), v.get("rec_yds"))
        result = {
            "touches": touches,
            "scrimmage_yards": yards,
            "yards_per_touch": _ratio(yards, touches),
            "scrimmage_yards_per_game": _ratio(yards, games),
            "catch_pct": _ratio(v.get("rec"), v.get("targets"), 100),
            "fumbles_lost": v.get("fumbles_lost"),
            "epa": _rounded(v.get("epa")),
        }
    elif group in {"wr", "te"}:
        result = {
            "catch_pct": _ratio(v.get("rec"), v.get("targets"), 100),
            "rec_yards_per_target": _ratio(v.get("rec_yds"), v.get("targets")),
            "rec_yards_per_game": _ratio(v.get("rec_yds"), games),
            "rec_td_pct": _ratio(v.get("rec_td"), v.get("targets"), 100),
            "target_share": _rounded(v.get("target_share")),
            "fumbles_lost": v.get("fumbles_lost"),
            "epa": _rounded(v.get("epa")),
        }
    elif group == "def":
        result = {
            "tackles_per_game": _ratio(v.get("tackles"), games),
            "sacks_per_game": _ratio(v.get("def_sacks"), games),
            "forced_fumbles": v.get("forced_fumbles"),
            "fumble_recoveries": v.get("fumble_recoveries"),
            "interception_yards": v.get("interception_yds"),
        }
    elif group == "k":
        fgm, xpm = v.get("fgm"), v.get("xpm")
        points = fgm * 3 + xpm if fgm is not None and xpm is not None else None
        result = {
            "long_fg_pct": _ratio(v.get("long_fgm"), v.get("long_fga"), 100),
            "xp_pct": _ratio(xpm, v.get("xpa"), 100),
            "kicking_points_per_game": _ratio(points, games),
        }
    elif group == "p":
        result = {
            "net_punt_avg": _rounded(v.get("net_punt_avg")),
            "punt_inside20_pct": _ratio(v.get("punt_inside20"), v.get("punts"), 100),
            "punts_per_game": _ratio(v.get("punts"), games),
        }
    elif group == "ret":
        returns = _add(v.get("punt_returns"), v.get("kick_returns"))
        yards = _add(v.get("punt_return_yds"), v.get("kick_return_yds"))
        result = {
            "yards_per_return": _ratio(yards, returns),
            "return_yards_per_game": _ratio(yards, games),
            "return_td_pct": _ratio(v.get("return_td"), returns, 100),
        }
    else:
        return None
    return NflPlayerAdvancedStats(**result)
