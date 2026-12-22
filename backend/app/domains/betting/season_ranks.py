"""League ranks from the nightly NBA and WNBA season logs.

Counting averages come from the base game logs. Advanced numbers come from
the same possession-weighted means the pages already use. Rank 1 is best.
Ties share a rank and the next rank skips.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.core.wnba_abbrevs import canonical_abbrev as canonical_wnba_abbrev
from app.domains.betting import season_log_cache as cache
from app.domains.betting.basketball_advanced_stats import (
    canonical_nba_abbrev,
    player_advanced_index,
    team_advanced_index,
)
from app.domains.betting.player_match_keys import match_player_key

logger = logging.getLogger(__name__)

RANK_VERSION = 1
# path+mtime of the ranks file. A missing file stays an empty document.
_rank_document_memory: dict[str, tuple[int, dict[str, Any]]] = {}

# Counting averages on the season-team block are numbers. Everything else is
# the display string the ranks file already formatted.
_TEAM_FLOATS = ("pts", "reb", "ast", "stl", "blk", "to")
_TEAM_STRINGS = (
    "fg_pct",
    "fg3_pct",
    "ft_pct",
    "efg_pct",
    "ts_pct",
    "ast_pct",
    "ast_to",
    "oreb_pct",
    "dreb_pct",
    "reb_pct",
    "tov_pct",
    "off_rtg",
    "def_rtg",
    "net_rtg",
    "pace",
    "pie",
)
_ROSTER_STRINGS = (
    "min",
    "pts",
    "reb",
    "ast",
    "stl",
    "blk",
    "to",
    "fgm",
    "fga",
    "fg_pct",
    "fg3m",
    "fg3a",
    "fg3_pct",
    "ftm",
    "fta",
    "ft_pct",
    "oreb",
    "dreb",
    "pf",
    "usg_pct",
    "efg_pct",
    "ts_pct",
    "ast_pct",
    "ast_to",
    "oreb_pct",
    "dreb_pct",
    "reb_pct",
    "tov_pct",
    "off_rtg",
    "def_rtg",
    "net_rtg",
    "pie",
    "plus_minus",
)
_GAME_LEADER_STATS = (
    ("ppg", "PPG", "pts"),
    ("rpg", "RPG", "reb"),
    ("apg", "APG", "ast"),
)
_PREVIEW_LEADER_STATS = (
    *_GAME_LEADER_STATS,
    ("bpg", "BPG", "blk"),
    ("spg", "SPG", "stl"),
)

# Per-game counting stats. The source column is the game log field.
_COUNTING = (
    ("pts", "PTS"),
    ("reb", "REB"),
    ("ast", "AST"),
    ("stl", "STL"),
    ("blk", "BLK"),
    ("to", "TOV"),
    ("min", "MIN"),
    ("fgm", "FGM"),
    ("fga", "FGA"),
    ("fg3m", "FG3M"),
    ("fg3a", "FG3A"),
    ("ftm", "FTM"),
    ("fta", "FTA"),
    ("oreb", "OREB"),
    ("dreb", "DREB"),
    ("pf", "PF"),
)
_SHOOTING = (
    ("fg_pct", "FGM", "FGA"),
    ("fg3_pct", "FG3M", "FG3A"),
    ("ft_pct", "FTM", "FTA"),
)
# Fewer turnovers, a lower turnover rate, and a lower defensive rating are better.
_LOWER_IS_BETTER = frozenset({"to", "tov_pct", "def_rtg"})
_LEAGUES = ("nba", "wnba")
_LEADER_FIELDS = {
    "ppg": ("pts", "pts_rank"),
    "rpg": ("reb", "reb_rank"),
    "apg": ("ast", "ast_rank"),
    "bpg": ("blk", "blk_rank"),
    "spg": ("stl", "stl_rank"),
}


def build_ranks(payload: dict[str, Any], *, league: str) -> dict[str, Any]:
    """Build the ranks document for one current-season log file."""
    if league not in _LEAGUES:
        raise ValueError(f"league must be nba or wnba, got: {league}")
    logs = payload.get("logs") if isinstance(payload, dict) else None
    if not isinstance(logs, dict):
        logs = {}
    spell = canonical_nba_abbrev if league == "nba" else canonical_wnba_abbrev
    players = _counting_players(_rows(logs, "player_base"), spell)
    teams = _counting_teams(_rows(logs, "team_base"), spell)
    _merge_advanced(players, player_advanced_index(_rows(logs, "player_adv")))
    _merge_advanced(
        teams,
        team_advanced_index(_rows(logs, "team_adv"), canonicalize=spell),
    )
    _apply_ranks(players)
    _apply_ranks(teams)
    return {
        "version": RANK_VERSION,
        "season": _text(payload.get("season")),
        "source_fetched_at": _clock(payload.get("fetched_at")),
        "teams": teams,
        "players": players,
    }


def _rows(logs: dict[str, Any], key: str) -> list[Any]:
    rows = logs.get(key)
    return rows if isinstance(rows, list) else []


def _counting_players(
    rows: list[Any], spell
) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = match_player_key(str(row.get("PLAYER_NAME") or ""))
        if not key:
            continue
        grouped.setdefault(key, []).append(row)
    entries: dict[str, dict[str, Any]] = {}
    for key, group in grouped.items():
        chosen = _dedupe(_competitive_or_all(group))
        if not chosen:
            continue
        latest = _latest(chosen)
        entry: dict[str, Any] = {"gp": len(chosen)}
        name = _text(latest.get("PLAYER_NAME"))
        if name is not None:
            entry["name"] = name
        player_id = latest.get("PLAYER_ID")
        if player_id is not None and str(player_id).strip():
            entry["player_id"] = str(player_id).strip()
        team = spell(str(latest.get("TEAM_ABBREVIATION") or ""))
        if team:
            entry["team"] = team
        _fill_counting(entry, chosen, include_plus_minus=True)
        entries[key] = entry
    return entries


def _counting_teams(rows: list[Any], spell) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        abbrev = spell(str(row.get("TEAM_ABBREVIATION") or ""))
        if not abbrev:
            continue
        grouped.setdefault(abbrev, []).append(row)
    entries: dict[str, dict[str, Any]] = {}
    for abbrev, group in grouped.items():
        chosen = _dedupe(_competitive_or_all(group))
        if not chosen:
            continue
        entry: dict[str, Any] = {"gp": len(chosen)}
        _fill_counting(entry, chosen, include_plus_minus=False)
        entries[abbrev] = entry
    return entries


def _fill_counting(
    entry: dict[str, Any], rows: list[dict[str, Any]], *, include_plus_minus: bool
) -> None:
    games = len(rows)
    if games == 0:
        return
    # Team ranks keep the original counting set. Player preview rows also
    # need makes, attempts, rebound splits, fouls, and minutes.
    player_only = {
        "fgm",
        "fga",
        "fg3m",
        "fg3a",
        "ftm",
        "fta",
        "oreb",
        "dreb",
        "pf",
        "min",
    }
    for field, source in _COUNTING:
        if field in player_only and not include_plus_minus:
            continue
        total = _sum(rows, source)
        if total is None:
            continue
        entry[field] = _points(total / games)
    if include_plus_minus:
        total = _sum(rows, "PLUS_MINUS")
        if total is not None:
            entry["plus_minus"] = _signed(total / games)
    for field, made, attempted in _SHOOTING:
        makes = _sum(rows, made)
        attempts = _sum(rows, attempted)
        if makes is None or attempts is None or attempts <= 0:
            continue
        entry[field] = _points(makes / attempts * 100)


def _merge_advanced(entries: dict[str, dict[str, Any]], advanced: dict[str, Any]) -> None:
    for key, stats in advanced.items():
        if not isinstance(stats, dict):
            continue
        entry = entries.setdefault(key, {})
        for field, value in stats.items():
            # The advanced index ranks on its own. This file ranks once, below.
            if str(field).endswith("_rank") or not isinstance(value, str):
                continue
            entry[field] = value


def _apply_ranks(entries: dict[str, dict[str, Any]]) -> None:
    fields: set[str] = set()
    for entry in entries.values():
        for field, value in entry.items():
            if isinstance(value, str) and _number(value) is not None:
                fields.add(field)
    for field in fields:
        values = {
            key: number
            for key, entry in entries.items()
            if (number := _number(entry.get(field))) is not None
        }
        ranks = _ranks(values, lower_is_better=field in _LOWER_IS_BETTER)
        for key, rank in ranks.items():
            entries[key][f"{field}_rank"] = rank


def _competitive_or_all(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    competitive = [row for row in rows if row.get("SEASON_TYPE") != "Pre Season"]
    return competitive or rows


def _dedupe(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the first row for a game id.

    A repeated id would add the points twice and still count as one game.
    """
    seen: set[Any] = set()
    chosen: list[dict[str, Any]] = []
    for row in rows:
        game_id = row.get("GAME_ID")
        if game_id is not None:
            if game_id in seen:
                continue
            seen.add(game_id)
        chosen.append(row)
    return chosen


def _latest(rows: list[dict[str, Any]]) -> dict[str, Any]:
    best = rows[0]
    best_date = str(best.get("GAME_DATE") or "")
    for row in rows[1:]:
        date = str(row.get("GAME_DATE") or "")
        if date >= best_date:
            best = row
            best_date = date
    return best


def _sum(rows: list[dict[str, Any]], field: str) -> float | None:
    total = 0.0
    found = False
    for row in rows:
        number = _number(row.get(field))
        if number is None:
            continue
        total += number
        found = True
    return total if found else None


def _ranks(values: dict[str, float], *, lower_is_better: bool) -> dict[str, int]:
    ordered = sorted(values, key=lambda key: values[key], reverse=not lower_is_better)
    ranks: dict[str, int] = {}
    index = 0
    while index < len(ordered):
        tie_end = index + 1
        while tie_end < len(ordered) and values[ordered[tie_end]] == values[ordered[index]]:
            tie_end += 1
        for tied in range(index, tie_end):
            ranks[ordered[tied]] = index + 1
        index = tie_end
    return ranks


def _points(value: float) -> str:
    return f"{value:.1f}"


def _signed(value: float) -> str:
    text = _points(value)
    if value > 0:
        return f"+{text}"
    return text


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _clock(value: Any) -> float | None:
    number = _number(value)
    if number is None:
        return None
    return float(number)


def leader_stat(
    players: dict[str, dict[str, Any]], name: str, key: str
) -> tuple[str | None, int | None]:
    """League average and rank for one leader card, matched by player name."""
    fields = _LEADER_FIELDS.get(key)
    if fields is None or not isinstance(players, dict):
        return None, None
    entry = players.get(match_player_key(name))
    if not isinstance(entry, dict):
        return None, None
    value_key, rank_key = fields
    value = entry.get(value_key)
    rank = entry.get(rank_key)
    shown = value if isinstance(value, str) and value else None
    league_rank = rank if isinstance(rank, int) and not isinstance(rank, bool) else None
    return shown, league_rank


def clear_season_ranks_cache() -> None:
    _rank_document_memory.clear()


def load_season_ranks(league: str) -> dict[str, Any]:
    """Teams and players in `{league}_ranks.json`.

    A missing, unreadable, or wrong-version file is an empty document. The
    page leaves those stats blank. There is no ESPN fallback.
    """
    if league not in _LEAGUES:
        raise ValueError(f"league must be nba or wnba, got: {league}")
    path = cache.CACHE_DIR / f"{league}_ranks.json"
    try:
        mtime = path.stat().st_mtime_ns
    except OSError:
        mtime = -1
    memory_key = f"{cache.CACHE_DIR}:{league}"
    remembered = _rank_document_memory.get(memory_key)
    if remembered is not None and remembered[0] == mtime:
        return remembered[1]
    document = _read_rank_document(path)
    _rank_document_memory[memory_key] = (mtime, document)
    return document


def load_player_ranks(league: str) -> dict[str, dict[str, Any]]:
    """Players in the ranks file, keyed by match_player_key."""
    players = load_season_ranks(league).get("players")
    return players if isinstance(players, dict) else {}


def player_entry(players: dict[str, Any], name: str) -> dict[str, Any]:
    entry = players.get(match_player_key(name)) if isinstance(players, dict) else None
    return entry if isinstance(entry, dict) else {}


def roster_stat_fields(entry: dict[str, Any]) -> dict[str, Any]:
    """Counting and advanced displays for one roster row. No ESPN-only fields."""
    if not isinstance(entry, dict):
        return {}
    fields: dict[str, Any] = {}
    gp = entry.get("gp")
    if isinstance(gp, int) and not isinstance(gp, bool):
        fields["gp"] = gp
    for field in _ROSTER_STRINGS:
        value = entry.get(field)
        if isinstance(value, str) and value:
            fields[field] = value
    return fields


def team_lines_for_game(
    league: str, away_abbrev: str, home_abbrev: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Season team block for the two sides, looked up by canonical abbreviation."""
    spell = canonical_nba_abbrev if league == "nba" else canonical_wnba_abbrev
    teams = load_season_ranks(league).get("teams")
    if not isinstance(teams, dict):
        teams = {}
    return (
        _team_stat_fields(teams.get(spell(away_abbrev))),
        _team_stat_fields(teams.get(spell(home_abbrev))),
    )


def best_entry_index(entries: list[dict[str, Any] | None], field: str) -> int | None:
    """Index of the highest value. The earlier row wins a tie."""
    best_index: int | None = None
    best_value: float | None = None
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        value = _number(entry.get(field))
        if value is None:
            continue
        if best_value is None or value > best_value:
            best_index = index
            best_value = value
    return best_index


def preview_leader_rows(players: dict[str, Any], names: list[str]) -> list[dict[str, Any]]:
    """Best roster player for each preview card, with that player's league rank."""
    entries = [player_entry(players, name) for name in names]
    rows: list[dict[str, Any]] = []
    for key, label, field in _PREVIEW_LEADER_STATS:
        index = best_entry_index(entries, field)
        if index is None:
            continue
        entry = entries[index]
        value = entry.get(field)
        if not isinstance(value, str) or not value:
            continue
        rank = entry.get(f"{field}_rank")
        rows.append(
            {
                "key": key,
                "label": label,
                "value": value,
                "rank": rank if isinstance(rank, int) and not isinstance(rank, bool) else None,
                "name": names[index],
            }
        )
    return rows


def game_leader_picks(
    league: str,
    away_abbrev: str,
    home_abbrev: str,
    *,
    players: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """One card per stat: the better side's leader. Away wins a tie.

    ``players`` lets a test pass the map directly. The page omits it and
    reads the ranks file.
    """
    if league not in _LEAGUES:
        raise ValueError(f"league must be nba or wnba, got: {league}")
    spell = canonical_nba_abbrev if league == "nba" else canonical_wnba_abbrev
    pool = players if players is not None else load_player_ranks(league)
    away_key = spell(away_abbrev)
    home_key = spell(home_abbrev)
    away_rows: list[dict[str, Any]] = []
    home_rows: list[dict[str, Any]] = []
    for entry in pool.values():
        if not isinstance(entry, dict):
            continue
        team = spell(str(entry.get("team") or ""))
        if team and team == away_key:
            away_rows.append(entry)
        elif team and team == home_key:
            home_rows.append(entry)
    picks: list[dict[str, Any]] = []
    for key, label, field in _GAME_LEADER_STATS:
        winner, side, abbrev = _prefer_away(
            _best_entry(away_rows, field),
            _best_entry(home_rows, field),
            field,
            away_abbrev,
            home_abbrev,
        )
        if winner is None:
            continue
        value = winner.get(field)
        name = winner.get("name")
        if not isinstance(value, str) or not value or not isinstance(name, str) or not name:
            continue
        rank = winner.get(f"{field}_rank")
        picks.append(
            {
                "key": key,
                "label": label,
                "rank": rank if isinstance(rank, int) and not isinstance(rank, bool) else None,
                "value": value,
                "name": name,
                "player_key": match_player_key(name),
                "team_abbrev": abbrev,
                "side": side,
            }
        )
    return picks


def summary_athlete_index(payload: dict[str, Any]) -> dict[str, dict[str, str | None]]:
    """ESPN id and headshot from the game summary, keyed by match_player_key."""
    found: dict[str, dict[str, str | None]] = {}
    if not isinstance(payload, dict):
        return found
    for athlete in _iter_summary_athletes(payload):
        name = str(athlete.get("displayName") or athlete.get("fullName") or "").strip()
        player_id = str(athlete.get("id") or "").strip()
        key = match_player_key(name)
        if not key or not player_id or key in found:
            continue
        found[key] = {
            "player_id": player_id,
            "headshot_url": _summary_headshot(athlete),
        }
    return found


def _team_stat_fields(entry: Any) -> dict[str, Any]:
    if not isinstance(entry, dict):
        return {}
    fields: dict[str, Any] = {}
    for field in _TEAM_FLOATS:
        number = _number(entry.get(field))
        if number is None:
            continue
        fields[field] = round(number, 1)
        rank = _stat_rank(entry, field)
        if rank is not None:
            fields[f"{field}_rank"] = rank
    for field in _TEAM_STRINGS:
        value = entry.get(field)
        if not isinstance(value, str) or not value:
            continue
        fields[field] = value
        rank = _stat_rank(entry, field)
        if rank is not None:
            fields[f"{field}_rank"] = rank
    return fields


def _stat_rank(entry: dict[str, Any], field: str) -> int | None:
    rank = entry.get(f"{field}_rank")
    if isinstance(rank, bool) or not isinstance(rank, int):
        return None
    return rank


def _best_entry(entries: list[dict[str, Any]], field: str) -> dict[str, Any] | None:
    index = best_entry_index(entries, field)
    if index is None:
        return None
    return entries[index]


def _prefer_away(
    away: dict[str, Any] | None,
    home: dict[str, Any] | None,
    field: str,
    away_abbrev: str,
    home_abbrev: str,
) -> tuple[dict[str, Any] | None, str, str]:
    if away is None:
        return home, "home", home_abbrev
    if home is None:
        return away, "away", away_abbrev
    away_value = _number(away.get(field))
    home_value = _number(home.get(field))
    if away_value is None:
        return home, "home", home_abbrev
    if home_value is None or away_value >= home_value:
        return away, "away", away_abbrev
    return home, "home", home_abbrev


def _summary_headshot(athlete: dict[str, Any]) -> str | None:
    headshot = athlete.get("headshot")
    if isinstance(headshot, dict):
        href = str(headshot.get("href") or "").strip()
        return href or None
    if isinstance(headshot, str):
        return headshot.strip() or None
    return None


def _iter_summary_athletes(payload: dict[str, Any]):
    for block in payload.get("leaders") or []:
        if not isinstance(block, dict):
            continue
        for category in block.get("leaders") or []:
            if not isinstance(category, dict):
                continue
            for entry in category.get("leaders") or []:
                athlete = entry.get("athlete") if isinstance(entry, dict) else None
                if isinstance(athlete, dict):
                    yield athlete
    box = payload.get("boxscore")
    teams = box.get("players") if isinstance(box, dict) else None
    for team in teams or []:
        if not isinstance(team, dict):
            continue
        for stat in team.get("statistics") or []:
            if not isinstance(stat, dict):
                continue
            for row in stat.get("athletes") or []:
                athlete = row.get("athlete") if isinstance(row, dict) else None
                if isinstance(athlete, dict):
                    yield athlete


def _read_rank_document(path: Path) -> dict[str, Any]:
    empty = {"teams": {}, "players": {}}
    if not path.is_file():
        return empty
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("season ranks read failed %s: %s", path, exc)
        return empty
    if not isinstance(payload, dict) or payload.get("version") != RANK_VERSION:
        return empty
    return {
        "teams": _dict_rows(payload.get("teams")),
        "players": _dict_rows(payload.get("players")),
    }


def _dict_rows(raw: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, dict):
        return {}
    return {
        str(key): value
        for key, value in raw.items()
        if isinstance(value, dict)
    }
