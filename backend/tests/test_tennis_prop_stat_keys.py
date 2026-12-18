from app.domains.tennis.prop_stat_keys import canonical_tennis_stat_key


def test_book_labels_share_one_key():
    assert canonical_tennis_stat_key("Aces") == "aces"
    assert canonical_tennis_stat_key("aces") == "aces"
    assert canonical_tennis_stat_key("player_total_aces") == "aces"
    assert canonical_tennis_stat_key("Double Faults") == "double_faults"
    assert canonical_tennis_stat_key("Games Won") == "games_won"
    assert canonical_tennis_stat_key("Total Games Won") == "games_won"
    assert canonical_tennis_stat_key("Break Points") == "break_points"
    assert canonical_tennis_stat_key("Break Points Won") == "break_points"
    assert canonical_tennis_stat_key("breakpoints_won") == "break_points"
    assert canonical_tennis_stat_key("Total Games") == "games_played"
    assert canonical_tennis_stat_key("tie_breakers_played") == "tie_breaks"
    assert canonical_tennis_stat_key("Tie Breaks") == "tie_breaks"
    assert canonical_tennis_stat_key("tiebreaks") == "tie_breaks"
    assert canonical_tennis_stat_key("Sets Won") == "sets_won"
    assert canonical_tennis_stat_key("Games Played") == "games_played"


def test_set_by_set_and_match_markets_are_ignored():
    assert canonical_tennis_stat_key("1st Set Games Won") is None
    assert canonical_tennis_stat_key("Set 2 Aces") is None
    assert canonical_tennis_stat_key("Fantasy Score") is None
    assert canonical_tennis_stat_key("Total Sets") is None
    assert canonical_tennis_stat_key("moneyline") is None
    assert canonical_tennis_stat_key("points") is None
    assert canonical_tennis_stat_key("") is None
