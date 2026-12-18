from datetime import date

from app.domains.nba.game_detail import records_from_team_logs


def test_records_from_team_logs_counts_games_before_tip():
    rows = [
        {
            "TEAM_ABBREVIATION": "OKC",
            "GAME_DATE": "2026-12-01",
            "MIN": 240,
            "WL": "W",
            "MATCHUP": "OKC vs. CHA",
        },
        {
            "TEAM_ABBREVIATION": "OKC",
            "GAME_DATE": "2026-12-03",
            "MIN": 240,
            "WL": "L",
            "MATCHUP": "OKC @ CHA",
        },
        {
            "TEAM_ABBREVIATION": "CHA",
            "GAME_DATE": "2026-12-01",
            "MIN": 240,
            "WL": "L",
            "MATCHUP": "CHA @ OKC",
        },
        {
            "TEAM_ABBREVIATION": "OKC",
            "GAME_DATE": "2026-12-20",
            "MIN": 240,
            "WL": "W",
            "MATCHUP": "OKC vs. BOS",
        },
    ]

    mapping = records_from_team_logs(
        [("away", "OKC"), ("home", "CHA")],
        rows,
        before=date(2026, 12, 18),
    )

    assert mapping["away"] == ("1-1", "1-1")
    assert mapping["home"] == ("0-1", "0-1")
