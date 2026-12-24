"""Map odds-API closing outcomes onto per-book NBA team boards."""

from __future__ import annotations

from typing import Any

from app.core.odds_api import get_closing_quotes
from app.core.scraper_team_odds import nba_abbrev
from app.core.team_odds_lines import build_team_odds_lines
from app.domains.nba.schemas_odds_lines import NbaOddsLinesResponse


def _canonical_team(label: str | None) -> str | None:
    mapped = nba_abbrev(label)
    if mapped:
        return mapped
    upper = str(label or "").strip().upper()
    if upper == "UTAH":
        return "UTA"
    return upper or None


def build_nba_odds_lines(
    raw_rows: list[dict[str, Any]],
    *,
    away: str,
    home: str,
) -> NbaOddsLinesResponse:
    return build_team_odds_lines(
        raw_rows,
        away=away,
        home=home,
        canonical=_canonical_team,
    )


def get_nba_odds_lines(date: str, away: str, home: str) -> NbaOddsLinesResponse:
    raw = get_closing_quotes("nba", date, kind="game", upcoming=True)
    return build_nba_odds_lines(raw, away=away, home=home)
