"""Map odds-API closing outcomes onto per-book NFL team boards."""

from __future__ import annotations

from app.core.odds_api import get_closing_quotes
from app.core.scraper_team_odds import nfl_abbrev
from app.core.team_odds_lines import build_team_odds_lines
from app.domains.nba.schemas_odds_lines import NbaOddsLinesResponse


def _canonical_team(label: str | None) -> str | None:
    mapped = nfl_abbrev(label)
    if mapped:
        return mapped
    upper = str(label or "").strip().upper()
    return upper or None


def get_nfl_odds_lines(date: str, away: str, home: str) -> NbaOddsLinesResponse:
    raw = get_closing_quotes("nfl", date, kind="game", upcoming=True)
    return build_team_odds_lines(
        raw,
        away=away,
        home=home,
        canonical=_canonical_team,
    )
