"""RotoWire injury badges, short statuses, and the slate heading."""

from __future__ import annotations

from datetime import date

from bs4 import BeautifulSoup

from src.scrapers.nba.rotowire_starters_scraper import DailyLineups


def _lineups(html: str) -> DailyLineups:
    scraper = DailyLineups.__new__(DailyLineups)
    scraper.league = "nba"
    scraper.url = "https://example.test"
    scraper.team_abbreviations = {}
    scraper.data = []
    scraper.soup = BeautifulSoup(html, "html.parser")
    return scraper


def _injured_list(badge: str, title: str = "Very Likely To Play") -> BeautifulSoup:
    html = f"""
    <ul>
      <li class="lineup__player has-injury-status" title="{title}">
        <a title="Goga Bitadze">G. Bitadze</a>
        <span class="lineup__inj">{badge}</span>
      </li>
    </ul>
    """
    return BeautifulSoup(html, "html.parser").ul


def test_ofs_badge_counts_as_out_even_when_the_title_says_likely() -> None:
    scraper = _lineups("<html></html>")
    injured = scraper._get_injured_players(_injured_list("OFS"))
    assert "Goga Bitadze" in injured["out"]
    assert "Goga Bitadze" not in injured["questionable"]


def test_doubt_short_form_counts_as_questionable() -> None:
    scraper = _lineups("<html></html>")
    injured = scraper._get_injured_players(_injured_list("Doubt", title="Toss Up To Play"))
    assert "Goga Bitadze" in injured["questionable"]
    assert "Goga Bitadze" not in injured["out"]


def test_doubtful_still_counts_as_questionable() -> None:
    scraper = _lineups("<html></html>")
    injured = scraper._get_injured_players(
        _injured_list("Doubtful", title="Toss Up To Play")
    )
    assert "Goga Bitadze" in injured["questionable"]


def test_slate_date_comes_from_the_page_heading() -> None:
    scraper = _lineups(
        """
        <html><body>
          <div class="page-title__secondary">Starting lineups for December 26, 2026</div>
        </body></html>
        """
    )
    assert scraper.slate_date() == date(2026, 12, 26)
