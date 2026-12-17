"""Underdog full-game team lines from the prediction-markets board."""

from __future__ import annotations

from pathlib import Path

from src.scrapers.nba import nba_underdog as ud
from src.scrapers.snapshot_io import read_snapshot
from src.scrapers.underdog_team_lines import (
    TeamLine,
    extract_team_lines,
    team_lines_params,
)


def _option(
    *,
    choice: str,
    header: str,
    american: str,
    subheader: str,
    status: str = "active",
) -> dict:
    return {
        "choice": choice,
        "selection_header": header,
        "selection_subheader": subheader,
        "american_price": american,
        "status": status,
    }


def _line(
    *,
    match_id: int,
    stat: str,
    display_stat: str,
    category: str = "core",
    stat_value: str | None = None,
    options: list[dict],
) -> dict:
    return {
        "stat_value": stat_value,
        "options": options,
        "over_under": {
            "category": category,
            "appearance_stat": {
                "match_id": match_id,
                "stat": stat,
                "display_stat": display_stat,
            },
        },
    }


def _payload() -> dict:
    return {
        "games": [
            {
                "id": 1,
                "sport_id": "NFL",
                "full_team_names_title": "Indianapolis Colts @ Tennessee Titans",
                "scheduled_at": "2030-12-20T18:00:00Z",
                "status": "scheduled",
            },
            {
                "id": 2,
                "sport_id": "NFL",
                "full_team_names_title": "Miami Dolphins @ Green Bay Packers",
                "scheduled_at": "2020-01-01T18:00:00Z",
                "status": "scheduled",
            },
            {
                "id": 3,
                "sport_id": "NBA",
                "full_team_names_title": "Chicago Bulls @ Dallas Mavericks",
                "scheduled_at": "2030-12-20T01:00:00Z",
                "status": "scheduled",
            },
        ],
        "over_under_lines": [
            _line(
                match_id=1,
                stat="moneyline",
                display_stat="Moneyline",
                options=[
                    _option(
                        choice="away",
                        header="Indianapolis Colts",
                        american="+152",
                        subheader="To win",
                    ),
                    _option(
                        choice="home",
                        header="Tennessee Titans",
                        american="-239",
                        subheader="To win",
                    ),
                ],
            ),
            _line(
                match_id=1,
                stat="spread",
                display_stat="Spread",
                stat_value="1.5",
                options=[
                    _option(
                        choice="away",
                        header="Indianapolis Colts",
                        american="-108",
                        subheader="-1.5 Spread",
                    ),
                    _option(
                        choice="home",
                        header="Tennessee Titans",
                        american="-117",
                        subheader="+1.5 Spread",
                    ),
                ],
            ),
            _line(
                match_id=1,
                stat="spread",
                display_stat="Spread",
                stat_value="7.5",
                options=[
                    _option(
                        choice="away",
                        header="Indianapolis Colts",
                        american="+250",
                        subheader="-7.5 Spread",
                    ),
                    _option(
                        choice="home",
                        header="Tennessee Titans",
                        american="-300",
                        subheader="+7.5 Spread",
                    ),
                ],
            ),
            _line(
                match_id=1,
                stat="points",
                display_stat="Total Points",
                stat_value="49.5",
                options=[
                    _option(
                        choice="higher",
                        header="IND @ TEN",
                        american="-132",
                        subheader="Over 49.5 Total Points",
                    ),
                    _option(
                        choice="lower",
                        header="IND @ TEN",
                        american="+109",
                        subheader="Under 49.5 Total Points",
                    ),
                ],
            ),
            _line(
                match_id=1,
                stat="period_1_spread",
                display_stat="Spread (1st Quarter)",
                category="partial_core",
                stat_value="3.5",
                options=[
                    _option(
                        choice="away",
                        header="Indianapolis Colts",
                        american="-110",
                        subheader="-3.5 Spread 1st Quarter",
                    ),
                    _option(
                        choice="home",
                        header="Tennessee Titans",
                        american="-110",
                        subheader="+3.5 Spread 1st Quarter",
                    ),
                ],
            ),
            _line(
                match_id=9,
                stat="nfl_championship_winner",
                display_stat="NFL Championship Winner",
                category="future",
                options=[
                    _option(
                        choice="competitor",
                        header="San Francisco 49ers",
                        american="+198",
                        subheader="NFL Championship Winner",
                    )
                ],
            ),
            _line(
                match_id=2,
                stat="moneyline",
                display_stat="Moneyline",
                options=[
                    _option(
                        choice="away",
                        header="Miami Dolphins",
                        american="+685",
                        subheader="To win",
                    ),
                    _option(
                        choice="home",
                        header="Green Bay Packers",
                        american="-910",
                        subheader="To win",
                    ),
                ],
            ),
            _line(
                match_id=3,
                stat="moneyline",
                display_stat="Moneyline",
                options=[
                    _option(
                        choice="away",
                        header="Chicago Bulls",
                        american="+140",
                        subheader="To win",
                    ),
                    _option(
                        choice="home",
                        header="Dallas Mavericks",
                        american="-160",
                        subheader="To win",
                    ),
                ],
            ),
        ],
    }


def test_team_lines_params_request_prediction_markets() -> None:
    assert team_lines_params("NBA") == {
        "product": "prediction_markets",
        "sport_id": "NBA",
    }
    assert team_lines_params(None) == {"product": "prediction_markets"}


def test_extract_keeps_full_game_moneyline_spread_and_total() -> None:
    rows = extract_team_lines(_payload(), frozenset({"NFL"}))
    by_market = {}
    for row in rows:
        by_market.setdefault(row.market, []).append(row)

    assert set(by_market) == {"moneyline", "spread", "total"}
    assert [(row.side, row.line, row.american) for row in by_market["moneyline"]] == [
        ("Indianapolis Colts", None, 152),
        ("Tennessee Titans", None, -239),
    ]
    assert [(row.side, row.line, row.american) for row in by_market["spread"]] == [
        ("Indianapolis Colts", -1.5, -108),
        ("Tennessee Titans", 1.5, -117),
    ]
    assert [(row.side, row.line, row.american) for row in by_market["total"]] == [
        ("over", 49.5, -132),
        ("under", 49.5, 109),
    ]
    assert {row.event_name for row in rows} == {"Indianapolis Colts @ Tennessee Titans"}
    assert {row.sport_id for row in rows} == {"NFL"}


def test_extract_keeps_total_goals_as_the_game_total() -> None:
    payload = {
        "games": [
            {
                "id": 8,
                "sport_id": "NHL",
                "full_team_names_title": "Boston Bruins @ Toronto Maple Leafs",
                "scheduled_at": "2030-12-20T00:00:00Z",
                "status": "scheduled",
            }
        ],
        "over_under_lines": [
            _line(
                match_id=8,
                stat="points",
                display_stat="Total Goals",
                stat_value="6.5",
                options=[
                    _option(choice="higher", header="BOS @ TOR", american="-115", subheader="Over 6.5"),
                    _option(choice="lower", header="BOS @ TOR", american="-105", subheader="Under 6.5"),
                ],
            )
        ],
    }
    rows = extract_team_lines(payload, frozenset({"NHL"}))
    assert [(row.market, row.side, row.line) for row in rows] == [
        ("total", "over", 6.5),
        ("total", "under", 6.5),
    ]


def test_save_picks_writes_team_lines_beside_props(tmp_path) -> None:
    props_path = tmp_path / "nba" / "props" / "underdog_nba_2026-12-16_210000.parquet"
    pick = ud.Pick(
        full_name="Victor Wembanyama",
        stat_name="points",
        stat_value=27.5,
        updated_at=None,
        choice="over",
        american_price=-112,
        payout_multiplier=1.0,
        sport_id="NBA",
    )
    line = TeamLine(
        market="moneyline",
        side="Dallas Mavericks",
        line=None,
        american=-239,
        event_name="Chicago Bulls @ Dallas Mavericks",
        start_time="2030-12-20T01:00:00Z",
        sport_id="NBA",
    )
    written_props, written_team = ud.save_picks([pick], str(props_path), team_lines=[line])
    assert Path(written_props).parent.name == "props"
    assert Path(written_team).parent.name == "team"
    assert read_snapshot(written_props)["picks"][0]["full_name"] == "Victor Wembanyama"
    assert read_snapshot(written_props)["game_lines"] == []
    assert read_snapshot(written_team)["picks"] == []
    assert read_snapshot(written_team)["game_lines"][0]["side"] == "Dallas Mavericks"
