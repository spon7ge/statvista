from app.domains.nba.prop_board_form import _date_key, h2h_count, h2h_rate, hit_rates, l10_form


def test_hit_rates_over_points_l5():
    splits = [
        {
            "GAME_DATE": f"2026-10-{i:02d}",
            "MIN": 30,
            "PTS": 30,
            "MATCHUP": "BOS @ NYK",
        }
        for i in range(1, 6)
    ]

    l5, l10, l15 = hit_rates("points", "over", 25.5, splits)

    assert (l5, l10, l15) == (100, 100, 100)


def test_hit_rates_l5_sorts_month_name_dates_chronologically():
    splits = [
        {"GAME_DATE": f"Nov {day}, 2025", "MIN": 30, "PTS": 30}
        for day in range(1, 6)
    ]
    splits.append({"GAME_DATE": "Oct 22, 2025", "MIN": 30, "PTS": 20})

    l5, _, _ = hit_rates("points", "over", 25.5, splits)

    assert l5 == 100


def test_h2h_rate_matches_local_opponent_abbreviation():
    splits = [
        {"GAME_DATE": "2026-10-02", "MIN": 30, "PTS": 20, "MATCHUP": "BOS vs. NYK"},
        {"GAME_DATE": "2026-10-01", "MIN": 30, "PTS": 30, "MATCHUP": "BOS @ LAL"},
    ]

    assert h2h_rate("points", "under", 25.5, splits, "nyk") == 100


def test_h2h_rate_matches_espn_slate_abbreviations_to_stats_matchups():
    splits = [
        {"GAME_DATE": "2026-01-02", "MIN": 30, "PTS": 28, "MATCHUP": "BOS @ NYK"},
        {"GAME_DATE": "2026-01-04", "MIN": 30, "PTS": 10, "MATCHUP": "OKC vs. SAS"},
        {"GAME_DATE": "2026-01-06", "MIN": 30, "PTS": 22, "MATCHUP": "MIL @ WAS"},
        {"GAME_DATE": "2026-01-08", "MIN": 30, "PTS": 16, "MATCHUP": "LAL vs. UTA"},
        {"GAME_DATE": "2026-01-10", "MIN": 30, "PTS": 31, "MATCHUP": "GSW @ NOP"},
        {"GAME_DATE": "2026-01-12", "MIN": 30, "PTS": 27, "MATCHUP": "LAL @ GSW"},
    ]

    assert h2h_rate("points", "over", 20.5, splits, "NY") == 100
    assert h2h_rate("points", "over", 20.5, splits, "SA") == 0
    assert h2h_rate("points", "over", 20.5, splits, "WSH") == 100
    assert h2h_rate("points", "over", 20.5, splits, "UTAH") == 0
    assert h2h_rate("points", "over", 20.5, splits, "NO") == 100
    assert h2h_rate("points", "over", 20.5, splits, "GS") == 100


def test_l10_form_excludes_the_tip_date_and_counts_a_missed_game():
    splits = [
        {
            "GAME_DATE": day,
            "MIN": 10 if day == "2026-12-12" else 32,
            "PTS": 30 if index % 2 == 0 else 10,
            "MATCHUP": "DAL vs. LAL" if index % 2 == 0 else "DAL @ BOS",
        }
        for index, day in enumerate(
            (
                "2026-12-17",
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
            )
        )
    ]

    form = l10_form(
        "points",
        "over",
        20.5,
        splits,
        season_min=30,
        team_dates=["2026-12-13", "2026-12-16", "2026-11-25"],
        before="2026-12-17",
    )

    assert [game["date"] for game in form["games"]][0] == "2026-12-16"
    assert "2026-12-17" not in [game["date"] for game in form["games"]]
    assert form["hits"] == {"hits": 5, "n": 10}
    assert hit_rates("points", "over", 20.5, splits)[1] == 50
    low = next(game for game in form["games"] if game["date"] == "2026-12-12")
    assert low["low_min"] is True
    assert low["home_away"] == "away"
    assert form["span_days"] == 21
    assert form["missed"] == 1
    assert form["avg"] == 20.0


def test_date_key_normalizes_iso_and_month_name_dates():
    assert _date_key({"GAME_DATE": "2026-10-20"}) == "2026-10-20"
    assert _date_key({"GAME_DATE": "2026-10-20T00:00:00"}) == "2026-10-20"
    assert _date_key({"GAME_DATE": "Oct 20, 2026"}) == "2026-10-20"
    assert _date_key({"GAME_DATE": "October 20, 2026"}) == "2026-10-20"
    assert _date_key({}) == ""


def test_h2h_count_is_hits_over_games():
    splits = [
        {"GAME_DATE": "2026-10-02", "MIN": 30, "PTS": 20, "MATCHUP": "BOS vs. NYK"},
        {"GAME_DATE": "2026-10-01", "MIN": 30, "PTS": 30, "MATCHUP": "BOS @ LAL"},
    ]

    assert h2h_count("points", "under", 25.5, splits, "nyk") == {"hits": 1, "n": 1}
