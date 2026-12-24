"""Map odds-API closing outcomes onto per-book MLB team boards."""

from __future__ import annotations

from app.core.odds_api import get_closing_quotes
from app.core.scraper_team_odds import mlb_abbrev
from app.core.team_odds_lines import build_team_odds_lines
from app.domains.nba.schemas_odds_lines import NbaOddsLinesResponse


def _canonical_team(label: str | None) -> str | None:
    mapped = mlb_abbrev(label)
    if mapped:
        return mapped
    upper = str(label or "").strip().upper()
    return upper or None


def get_mlb_odds_lines(date: str, away: str, home: str) -> NbaOddsLinesResponse:
    raw = get_closing_quotes("mlb", date, kind="game", upcoming=True)
    return build_team_odds_lines(
        raw,
        away=away,
        home=home,
        canonical=_canonical_team,
    )
