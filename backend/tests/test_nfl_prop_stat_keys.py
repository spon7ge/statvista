from app.domains.nfl.prop_stat_keys import canonical_nfl_stat_key


def test_prizepicks_and_sportsbook_names_share_one_key():
    assert canonical_nfl_stat_key("Pass Yards") == "passing_yards"
    assert canonical_nfl_stat_key("Passing Yards") == "passing_yards"
    assert canonical_nfl_stat_key("passing_yards") == "passing_yards"
    assert canonical_nfl_stat_key("Rush+Rec Yards") == "rushing_receiving_yards"


def test_combo_markets_do_not_collapse_into_a_component():
    assert canonical_nfl_stat_key("Passing TDs") == "passing_touchdowns"
    assert canonical_nfl_stat_key("Anytime Touchdown") == "touchdowns"
    assert canonical_nfl_stat_key("Passing + Rushing TDs") == "passing_rushing_touchdowns"


def test_basketball_and_game_markets_are_ignored():
    assert canonical_nfl_stat_key("points") is None
    assert canonical_nfl_stat_key("moneyline") is None
    assert canonical_nfl_stat_key("") is None
