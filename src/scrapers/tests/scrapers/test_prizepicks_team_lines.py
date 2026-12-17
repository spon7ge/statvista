"""PrizePicks full-game team lines from the public sport page."""

from __future__ import annotations

import importlib

import pytest

from src.scrapers.prizepicks_team_lines import (
    extract_team_lines,
    fetch_team_lines,
    multiplier_to_american,
)
from src.scrapers.snapshot_io import read_snapshot

_NFL_PAGE = """
<h2>Thursday, December 17, 2026</h2>
<h3><span>San Francisco</span>@ <span>Los Angeles</span></h3>
<h3>Game Projections</h3>
<a aria-label="See San Francisco 49ers stats">
  <img alt="San Francisco 49ers helmet" src="/sport/helmets/SF.webp"/>
  <span>SF</span>
</a>
<a aria-label="See Los Angeles Chargers stats">
  <img alt="Los Angeles Chargers helmet" src="/sport/helmets/LAC.webp"/>
  <span>LAC</span>
</a>
<a aria-label="SF Win — play on PrizePicks"><span>SF</span><span>1.13x</span></a>
<a aria-label="SF Spread — play on PrizePicks">
  <img src="/sport/projection-spread-minus.svg" alt=""/>
  <span>10.5</span><span>1.85x</span>
</a>
<a aria-label="SF Total — play on PrizePicks">
  <img src="/sport/projection-arrow-up.svg" alt=""/>
  <span>49.5</span><span>1.69x</span>
</a>
<a aria-label="LAC Win — play on PrizePicks"><span>LAC</span><span>5.26x</span></a>
<a aria-label="LAC Spread — play on PrizePicks">
  <img src="/sport/projection-spread-plus.svg" alt=""/>
  <span>10.5</span><span>1.88x</span>
</a>
<a aria-label="LAC Total — play on PrizePicks">
  <img src="/sport/projection-arrow-down.svg" alt=""/>
  <span>49.5</span><span>2.04x</span>
</a>
<h3>Player Projections</h3>
<a aria-label="XX Win — play on PrizePicks"><span>9.99x</span></a>
<h2>Saturday, December 19, 2026</h2>
<h3><span>Seattle</span>@ <span>Philadelphia</span></h3>
<h3>Game Projections</h3>
<a aria-label="SEA Win — play on PrizePicks"><span>1.50x</span></a>
"""


def test_multiplier_to_american_treats_2x_as_even_money() -> None:
    assert multiplier_to_american(2.0) == 100
    assert multiplier_to_american(1.13) == -769
    assert multiplier_to_american(5.26) == 426
    assert multiplier_to_american(1.0) is None


def test_extract_keeps_full_game_winner_spread_and_total() -> None:
    rows = extract_team_lines(_NFL_PAGE, "NFL")
    by_market = {}
    for row in rows:
        by_market.setdefault(row.market, []).append(
            (row.side, row.line, row.american, row.event_name, row.start_time)
        )

    assert by_market["moneyline"] == [
        (
            "San Francisco 49ers",
            None,
            -769,
            "San Francisco 49ers @ Los Angeles Chargers",
            "2026-12-17T00:00:00Z",
        ),
        (
            "Los Angeles Chargers",
            None,
            426,
            "San Francisco 49ers @ Los Angeles Chargers",
            "2026-12-17T00:00:00Z",
        ),
    ]
    assert by_market["spread"] == [
        ("San Francisco 49ers", -10.5, -118, "San Francisco 49ers @ Los Angeles Chargers", "2026-12-17T00:00:00Z"),
        ("Los Angeles Chargers", 10.5, -114, "San Francisco 49ers @ Los Angeles Chargers", "2026-12-17T00:00:00Z"),
    ]
    assert by_market["total"] == [
        ("over", 49.5, -145, "San Francisco 49ers @ Los Angeles Chargers", "2026-12-17T00:00:00Z"),
        ("under", 49.5, 104, "San Francisco 49ers @ Los Angeles Chargers", "2026-12-17T00:00:00Z"),
    ]
    assert all(row.sport_id == "NFL" for row in rows)
    assert len(rows) == 6


def test_extract_ignores_a_scoreboard_with_no_prices() -> None:
    html = """
    <h2>Wednesday, December 16, 2026</h2>
    <h3><a>Washington</a> @ <a>Boston</a></h3>
    <span>Final</span><span>114</span><span>119</span>
    """
    assert extract_team_lines(html, "NBA") == []


def test_fetch_team_lines_empty_when_sport_page_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Response:
        status_code = 404
        text = "missing"

    monkeypatch.setattr(
        "src.scrapers.prizepicks_team_lines.requests.get",
        lambda *args, **kwargs: _Response(),
    )
    assert fetch_team_lines("MLB") == []


def test_fetch_team_lines_rejects_unknown_league() -> None:
    with pytest.raises(ValueError):
        fetch_team_lines("CRICKET")


@pytest.mark.parametrize(
    "module_name",
    [
        "src.scrapers.nba.nba_prizepick",
        "src.scrapers.nfl.nfl_prizepick",
        "src.scrapers.mlb.mlb_prizepick",
        "src.scrapers.wnba.wnba_prizepick",
    ],
)
def test_save_projections_writes_team_file(module_name: str, tmp_path) -> None:
    mod = importlib.import_module(module_name)
    rows = extract_team_lines(_NFL_PAGE, "NFL")
    props_path = tmp_path / "props" / "prizepicks_nba_test.parquet"
    mod.save_projections([], str(props_path), league_label="NBA", team_lines=rows)
    props = read_snapshot(props_path)
    team = read_snapshot(tmp_path / "team" / "prizepicks_nba_test_team.parquet")
    assert props["projections"] == []
    assert props["game_lines"] == []
    assert team["projections"] == []
    assert team["game_lines"][0]["market"] == "moneyline"
    assert team["game_lines"][0]["american"] == -769
