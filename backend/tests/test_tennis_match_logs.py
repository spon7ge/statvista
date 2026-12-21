from app.domains.tennis.match_logs import games_from_row, parse_score


def test_straight_sets_count_games_and_sets():
    parsed = parse_score("6-4 6-4")
    assert parsed == (12, 8, 2, 0, 0)


def test_a_seven_six_set_is_a_tiebreak():
    assert parse_score("7-6(5) 6-4") == (13, 10, 2, 0, 1)


def test_a_bracketed_match_tiebreak_is_a_set_and_not_games():
    assert parse_score("3-6 6-3 [10-7]") == (9, 9, 2, 1, 1)


def test_retirement_keeps_played_games_and_drops_the_unfinished_set():
    assert parse_score("6-3 1-2 RET") == (7, 5, 1, 0, 0)


def test_a_walkover_has_no_score():
    assert parse_score("W/O") is None
    assert parse_score("") is None


def test_games_from_row_splits_winner_and_loser_stats():
    games = games_from_row(
        {
            "tourney_date": "20260102",
            "match_num": "1",
            "winner_name": "Sebastian Baez",
            "loser_name": "Jaume Munar",
            "score": "6-4 6-4",
            "w_ace": "0",
            "l_ace": "7",
            "w_df": "2",
            "l_df": "0",
            "w_bpSaved": "4",
            "w_bpFaced": "6",
            "l_bpSaved": "2",
            "l_bpFaced": "6",
        }
    )
    by_name = {game["player"]: game for game in games}
    assert by_name["Sebastian Baez"]["opponent"] == "Jaume Munar"
    assert by_name["Sebastian Baez"]["season"] == 2026
    assert by_name["Sebastian Baez"]["stats"]["aces"] == 0
    assert by_name["Sebastian Baez"]["stats"]["double_faults"] == 2
    assert by_name["Sebastian Baez"]["stats"]["games_won"] == 12
    assert by_name["Sebastian Baez"]["stats"]["games_played"] == 20
    assert by_name["Sebastian Baez"]["stats"]["sets_won"] == 2
    assert by_name["Sebastian Baez"]["stats"]["tie_breaks"] == 0
    assert by_name["Sebastian Baez"]["stats"]["break_points"] == 4
    assert by_name["Jaume Munar"]["stats"]["aces"] == 7
    assert by_name["Jaume Munar"]["stats"]["break_points"] == 2
    assert by_name["Jaume Munar"]["stats"]["sets_won"] == 0


def test_games_from_row_records_win_and_opponent_games():
    games = games_from_row(
        {
            "tourney_date": "20260102",
            "match_num": "1",
            "winner_name": "Sebastian Baez",
            "loser_name": "Jaume Munar",
            "score": "6-4 6-4",
        }
    )
    by_name = {game["player"]: game for game in games}
    assert by_name["Sebastian Baez"]["stats"]["won"] == 1
    assert by_name["Sebastian Baez"]["stats"]["opponent_games"] == 8
    assert by_name["Jaume Munar"]["stats"]["won"] == 0
    assert by_name["Jaume Munar"]["stats"]["opponent_games"] == 12


def test_a_blank_ace_cell_is_omitted():
    games = games_from_row(
        {
            "tourney_date": "20260102",
            "match_num": "2",
            "winner_name": "A",
            "loser_name": "B",
            "score": "6-0 6-0",
            "w_ace": "",
            "l_ace": "1",
        }
    )
    by_name = {game["player"]: game for game in games}
    assert "aces" not in by_name["A"]["stats"]
    assert by_name["B"]["stats"]["aces"] == 1
