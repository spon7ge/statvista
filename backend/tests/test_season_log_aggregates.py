"""Windows, true shooting ratios, and opponent-allowed ranks."""

from datetime import date

from app.domains.betting.season_log_aggregates import (
    allowed_table,
    average_line,
    span_days,
    team_form,
    window,
)


def _game(
    name: str,
    when: str,
    *,
    team: str = "DAL",
    opp: str = "LAL",
    home: bool = True,
    pts: int = 20,
    reb: int = 5,
    ast: int = 5,
    fg3m: int = 2,
    fgm: int = 8,
    fga: int = 16,
    minutes: int = 30,
    wl: str = "W",
    game_id: str = "001",
) -> dict:
    marker = "vs." if home else "@"
    return {
        "PLAYER_NAME": name,
        "TEAM_ABBREVIATION": team,
        "GAME_DATE": when,
        "GAME_ID": game_id,
        "MATCHUP": f"{team} {marker} {opp}",
        "WL": wl,
        "MIN": minutes,
        "PTS": pts,
        "REB": reb,
        "AST": ast,
        "STL": 1,
        "BLK": 0,
        "TOV": 2,
        "FG3M": fg3m,
        "FG3A": fg3m + 2,
        "FGM": fgm,
        "FGA": fga,
        "FTM": 4,
        "FTA": 4,
    }


def test_ratios_home_away_tip_date_and_a_traded_player():
    tip = date(2026, 12, 17)
    rows = [
        _game("Luka Doncic", "2026-12-17", pts=40, game_id="today"),
        _game("Luka Doncic", "2026-12-16", pts=30, fgm=10, fga=10, fg3m=4, team="DAL", home=True, game_id="a"),
        _game("Luka Doncic", "2026-12-15", pts=10, fgm=0, fga=10, fg3m=0, team="LAL", home=False, opp="BOS", game_id="b"),
        _game("Luka Doncic", "2026-12-14", minutes=0, pts=0, game_id="dnp"),
    ]
    recent = window(rows, before=tip, limit=5)
    assert [row["GAME_ID"] for row in recent] == ["a", "b"]
    line = average_line(recent)
    assert line is not None
    assert line["fg_pct"] == 50.0
    assert line["pts"] == 20.0
    assert line["fg3m"] == 2.0
    assert line["pra"] == 30.0
    home = [row for row in recent if " vs" in row["MATCHUP"]]
    away = [row for row in recent if " @" in row["MATCHUP"]]
    assert len(home) == 1 and len(away) == 1


def test_last_ten_keeps_games_across_a_three_week_gap():
    tip = date(2026, 12, 17)
    newest_first = [
        _game("Luka Doncic", when, game_id=when)
        for when in (
            "2026-12-16",
            "2026-12-14",
            "2026-12-12",
            "2026-12-10",
            "2026-12-08",
            "2026-12-06",
            "2026-12-04",
            "2026-12-02",
            "2026-11-30",
            "2026-11-25",
            "2026-11-01",
            "2026-10-01",
        )
    ]
    recent = window(newest_first, before=tip, limit=10)
    assert len(recent) == 10
    assert recent[-1]["GAME_DATE"] == "2026-11-25"
    assert span_days(recent) == 21


def test_allowed_rank_on_three_teams():
    tip = date(2026, 12, 17)
    rows = [
        _team("BOS", "LAL", "g1", pts=100, reb=40, ast=20, fg3m=10),
        _team("LAL", "BOS", "g1", pts=110, reb=42, ast=25, fg3m=14, home=False),
        _team("BOS", "NYK", "g2", pts=90, reb=38, ast=22, fg3m=8),
        _team("NYK", "BOS", "g2", pts=120, reb=50, ast=30, fg3m=16, home=False),
    ]
    table = allowed_table(rows, before=tip)
    # BOS allowed 110 and 120 points. LAL allowed 100. NYK allowed 90.
    assert table["NYK"]["pts"] == 90.0
    assert table["NYK"]["pts_rank"] == 1
    assert table["LAL"]["pts_rank"] == 2
    assert table["BOS"]["pts_rank"] == 3


def test_team_form_splits_home_and_away():
    tip = date(2026, 12, 17)
    rows = [
        _team("BOS", "LAL", "g1", wl="W", home=True),
        _team("BOS", "NYK", "g2", wl="L", home=False),
        _team("LAL", "BOS", "g1", wl="L", home=False),
    ]
    form = team_form(rows, "BOS", before=tip)
    assert form["record"] == "1-1"
    assert form["home"] == "1-0"
    assert form["away"] == "0-1"
    assert form["last_10"] == "1-1"


def _team(
    team: str,
    opp: str,
    game_id: str,
    *,
    pts: int = 100,
    reb: int = 40,
    ast: int = 20,
    fg3m: int = 10,
    home: bool = True,
    wl: str = "W",
) -> dict:
    row = _game(
        team,
        "2026-12-01",
        team=team,
        opp=opp,
        home=home,
        pts=pts,
        reb=reb,
        ast=ast,
        fg3m=fg3m,
        wl=wl,
        game_id=game_id,
    )
    row["TEAM_ABBREVIATION"] = team
    return row
