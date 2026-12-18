"""Canonical NFL player-prop stats shared by PrizePicks names and sportsbook keys."""

from __future__ import annotations

import re

_CANONICAL = frozenset(
    {
        "passing_yards",
        "passing_touchdowns",
        "passing_completions",
        "passing_attempts",
        "interceptions",
        "passing_rushing_yards",
        "passing_rushing_touchdowns",
        "longest_completion",
        "touchdowns",
        "rushing_yards",
        "rushing_attempts",
        "rushing_touchdowns",
        "receiving_yards",
        "receiving_touchdowns",
        "receptions",
        "rushing_receiving_yards",
        "longest_reception",
        "longest_rush",
        "kicking_points",
        "field_goals_made",
        "extra_points_made",
        "longest_field_goal",
        "sacks",
        "tackles",
        "tackles_assists",
    }
)

# Normalized scraper labels that are not already the canonical key.
_ALIASES: dict[str, str] = {
    "pass_yards": "passing_yards",
    "pass_yds": "passing_yards",
    "passing_yds": "passing_yards",
    "pass_tds": "passing_touchdowns",
    "passing_tds": "passing_touchdowns",
    "pass_touchdowns": "passing_touchdowns",
    "pass_completions": "passing_completions",
    "completions": "passing_completions",
    "pass_attempts": "passing_attempts",
    "interceptions_thrown": "interceptions",
    "passing_interceptions": "interceptions",
    "passing_and_rushing_yards": "passing_rushing_yards",
    "pass_rush_yards": "passing_rushing_yards",
    "pass_rushing_yards": "passing_rushing_yards",
    "passing_and_rushing_touchdowns": "passing_rushing_touchdowns",
    "passing_and_rushing_tds": "passing_rushing_touchdowns",
    "passing_rushing_tds": "passing_rushing_touchdowns",
    "pass_rush_tds": "passing_rushing_touchdowns",
    "longest_pass_completion": "longest_completion",
    "anytime_touchdown": "touchdowns",
    "anytime_td": "touchdowns",
    "to_score_a_touchdown": "touchdowns",
    "touchdown": "touchdowns",
    "tds": "touchdowns",
    "td": "touchdowns",
    "rush_yards": "rushing_yards",
    "rush_yds": "rushing_yards",
    "rushing_yds": "rushing_yards",
    "rush_attempts": "rushing_attempts",
    "rushing_tds": "rushing_touchdowns",
    "rush_tds": "rushing_touchdowns",
    "rush_touchdowns": "rushing_touchdowns",
    "rec_yards": "receiving_yards",
    "rec_yds": "receiving_yards",
    "receiving_yds": "receiving_yards",
    "receiving_tds": "receiving_touchdowns",
    "rec_tds": "receiving_touchdowns",
    "rec_touchdowns": "receiving_touchdowns",
    "reception": "receptions",
    "rushing_and_receiving_yards": "rushing_receiving_yards",
    "rush_rec_yards": "rushing_receiving_yards",
    "rush_and_rec_yards": "rushing_receiving_yards",
    "longest_receptions": "longest_reception",
    "longest_rushes": "longest_rush",
    "field_goals": "field_goals_made",
    "fg_made": "field_goals_made",
    "extra_points": "extra_points_made",
    "pats_made": "extra_points_made",
    "pat_made": "extra_points_made",
    "defensive_sacks": "sacks",
    "sack": "sacks",
    "tackle": "tackles",
    "tackles_and_assists": "tackles_assists",
    "tackles_plus_assists": "tackles_assists",
}

_NON_WORD = re.compile(r"[^a-z0-9]+")


def _norm(stat: str) -> str:
    text = stat.strip().lower().replace("&", " and ").replace("+", " ")
    return _NON_WORD.sub("_", text).strip("_")


def canonical_nfl_stat_key(stat: str) -> str | None:
    """Map a book label onto one NFL stat, or None for game and other-sport markets."""
    key = _norm(stat)
    if not key:
        return None
    if key in _CANONICAL:
        return key
    return _ALIASES.get(key)
