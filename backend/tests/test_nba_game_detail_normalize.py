import json
from pathlib import Path

from app.domains.nba.game_detail import (
    clear_game_detail_cache,
    normalize_espn_summary,
)

FIXTURES = Path(__file__).parent / "fixtures"


def setup_function() -> None:
    clear_game_detail_cache()


def test_normalize_espn_nba_summary_sets_league_and_teams() -> None:
    payload = json.loads((FIXTURES / "espn_nba_summary.json").read_text())

    detail = normalize_espn_summary(
        payload,
        espn_event_id="401810001",
        fetched_at="2026-10-15T17:30:00-04:00",
    )

    assert detail.league == "nba"
    assert detail.espn_event_id == "401810001"
    assert detail.away.abbrev == "NYK"
    assert detail.home.abbrev == "BOS"
    assert detail.line_score is None


def _summary(
    *,
    status_name: str,
    state: str,
    away_lines: list | None,
    home_lines: list | None,
    box: bool,
) -> dict:
    def competitor(side: str, team_id: str, abbrev: str, lines: list | None) -> dict:
        row: dict = {
            "homeAway": side,
            "score": "0",
            "team": {"id": team_id, "abbreviation": abbrev, "displayName": abbrev},
        }
        if lines is not None:
            row["linescores"] = lines
        return row

    payload: dict = {
        "header": {
            "competitions": [
                {
                    "status": {"type": {"name": status_name, "state": state}},
                    "competitors": [
                        competitor("away", "18", "NYK", away_lines),
                        competitor("home", "2", "BOS", home_lines),
                    ],
                }
            ]
        }
    }
    if not box:
        return payload
    labels = [
        "MIN",
        "PTS",
        "FG",
        "3PT",
        "FT",
        "REB",
        "AST",
        "TO",
        "STL",
        "BLK",
        "OREB",
        "DREB",
        "PF",
        "+/-",
    ]
    stats = ["32", "28", "10-18", "3-7", "5-6", "8", "4", "2", "1", "0", "2", "6", "3", "+8"]
    payload["boxscore"] = {
        "players": [
            {
                "team": {"id": "18"},
                "statistics": [
                    {
                        "labels": labels,
                        "totals": ["240", "110"] + [""] * 12,
                        "athletes": [
                            {
                                "starter": True,
                                "didNotPlay": False,
                                "athlete": {"id": "4065648", "displayName": "Jalen Brunson"},
                                "stats": stats,
                            },
                            {
                                "starter": False,
                                "didNotPlay": True,
                                "reason": "Coach's Decision",
                                "athlete": {"id": "4278073", "displayName": "Miles McBride"},
                                "stats": [],
                            },
                        ],
                    }
                ],
            }
        ]
    }
    return payload


def test_line_score_box_and_dnp_from_a_final_summary() -> None:
    detail = normalize_espn_summary(
        _summary(
            status_name="STATUS_FINAL",
            state="post",
            away_lines=[
                {"value": 28},
                {"value": 30},
                {"value": 22},
                {"value": 26},
                {"displayValue": "8"},
            ],
            home_lines=[{"value": 24}, {"value": 27}, {"value": 31}, {"value": 25}],
            box=True,
        ),
        espn_event_id="401810001",
        fetched_at="2026-12-17T23:00:00Z",
    )

    assert detail.line_score is not None
    assert detail.line_score.periods == ["1", "2", "3", "4", "OT"]
    assert detail.line_score.away == [28, 30, 22, 26, 8]
    assert detail.line_score.home == [24, 27, 31, 25, None]
    assert detail.box_score is not None
    starter = detail.box_score.away[0]
    assert starter.starter is True
    assert starter.espn_athlete_id == "4065648"
    assert starter.player_key == "jalen brunson"
    assert detail.box_score.columns == [
        "MIN",
        "PTS",
        "REB",
        "OREB",
        "DREB",
        "AST",
        "STL",
        "BLK",
        "+/-",
        "TOV",
        "PF",
        "FG",
        "3P",
        "FT",
        "TS%",
    ]
    assert starter.values == [
        "32",
        "28",
        "8",
        "2",
        "6",
        "4",
        "1",
        "0",
        "+8",
        "2",
        "3",
        "10-18",
        "3-7",
        "5-6",
        "67.8",
    ]
    dnp = detail.box_score.away[1]
    assert dnp.did_not_play is True
    assert dnp.dnp_reason == "Coach's Decision"
    assert dnp.player_key == "miles mcbride"
    assert dnp.values == [""] * 15
    assert detail.box_score.away_totals is not None
    assert detail.box_score.away_totals[0] == "240"
    assert detail.box_score.away_totals[1] == "110"
    assert detail.box_score.away_totals[-1] == ""
    assert detail.box_score.home_totals is None


def test_halftime_line_score_keeps_only_played_periods() -> None:
    detail = normalize_espn_summary(
        _summary(
            status_name="STATUS_HALFTIME",
            state="in",
            away_lines=[{"value": 32}, {"displayValue": ""}],
            home_lines=[{"value": 29}, {"value": 27}],
            box=False,
        ),
        espn_event_id="401810002",
        fetched_at="2026-12-17T20:00:00Z",
    )

    assert detail.status == "halftime"
    assert detail.line_score is not None
    assert detail.line_score.periods == ["1", "2"]
    assert detail.line_score.away == [32, None]
    assert detail.line_score.home == [29, 27]
    assert detail.box_score is None


def test_postponed_game_has_no_line_score() -> None:
    detail = normalize_espn_summary(
        _summary(
            status_name="STATUS_POSTPONED",
            state="pre",
            away_lines=None,
            home_lines=[],
            box=False,
        ),
        espn_event_id="401810003",
        fetched_at="2026-12-17T18:00:00Z",
    )

    assert detail.status_label == "Postponed"
    assert detail.line_score is None


def test_sixers_use_default_logo_instead_of_dark_logo() -> None:
    payload = json.loads(
        (FIXTURES / "espn_nba_summary_scheduled_houphi.json").read_text()
    )

    detail = normalize_espn_summary(
        payload,
        espn_event_id="401910179",
        fetched_at="2026-12-23T23:00:00Z",
    )

    teams = {detail.away.abbrev: detail.away, detail.home.abbrev: detail.home}
    assert teams["PHI"].logo_url == (
        "https://a.espncdn.com/i/teamlogos/nba/500/phi.png"
    )
    assert teams["HOU"].logo_url == (
        "https://a.espncdn.com/i/teamlogos/nba/500-dark/hou.png"
    )


def test_normalize_team_stats_formats_shooting_lines() -> None:
    payload = {
        "header": {
            "competitions": [
                {
                    "status": {
                        "type": {
                            "name": "STATUS_FINAL",
                            "state": "post",
                            "completed": True,
                        }
                    },
                    "competitors": [
                        {
                            "homeAway": "away",
                            "score": "108",
                            "team": {
                                "id": "24",
                                "abbreviation": "SA",
                                "displayName": "San Antonio Spurs",
                            },
                        },
                        {
                            "homeAway": "home",
                            "score": "114",
                            "team": {
                                "id": "18",
                                "abbreviation": "NY",
                                "displayName": "New York Knicks",
                            },
                        },
                    ],
                }
            ]
        },
        "boxscore": {
            "teams": [
                {
                    "homeAway": "away",
                    "statistics": [
                        {
                            "name": "fieldGoalsMade-fieldGoalsAttempted",
                            "displayValue": "28-83",
                        },
                        {"name": "fieldGoalPct", "displayValue": "34"},
                        {
                            "name": "threePointFieldGoalsMade-threePointFieldGoalsAttempted",
                            "displayValue": "11-40",
                        },
                        {"name": "threePointFieldGoalPct", "displayValue": "28"},
                        {
                            "name": "freeThrowsMade-freeThrowsAttempted",
                            "displayValue": "26-33",
                        },
                        {"name": "freeThrowPct", "displayValue": "79"},
                        {"name": "totalRebounds", "displayValue": "46"},
                    ],
                },
                {
                    "homeAway": "home",
                    "statistics": [
                        {
                            "name": "fieldGoalsMade-fieldGoalsAttempted",
                            "displayValue": "36-85",
                        },
                        {"name": "fieldGoalPct", "displayValue": "42"},
                        {
                            "name": "threePointFieldGoalsMade-threePointFieldGoalsAttempted",
                            "displayValue": "6-29",
                        },
                        {"name": "threePointFieldGoalPct", "displayValue": "21"},
                        {
                            "name": "freeThrowsMade-freeThrowsAttempted",
                            "displayValue": "13-17",
                        },
                        {"name": "freeThrowPct", "displayValue": "76"},
                        {"name": "totalRebounds", "displayValue": "49"},
                    ],
                },
            ]
        },
    }

    detail = normalize_espn_summary(
        payload,
        espn_event_id="401909097",
        fetched_at="2026-12-26T00:00:00Z",
    )

    assert detail.win_probability is not None
    shooting = {
        row.key: row for row in detail.win_probability.team_stats if row.key.endswith("_pct")
    }
    assert shooting["field_goal_pct"].label == "FG%"
    assert shooting["field_goal_pct"].away_display == "28-83(34%)"
    assert shooting["field_goal_pct"].home_display == "36-85(42%)"
    assert shooting["three_point_pct"].label == "3P%"
    assert shooting["three_point_pct"].away_display == "11-40(28%)"
    assert shooting["three_point_pct"].home_display == "6-29(21%)"
    assert shooting["free_throw_pct"].label == "FT%"
    assert shooting["free_throw_pct"].away_display == "26-33(79%)"
    assert shooting["free_throw_pct"].home_display == "13-17(76%)"
