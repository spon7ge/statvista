from app.domains.tennis.prop_stat_keys import (
    canonical_tennis_game_market,
    canonical_tennis_stat_key,
)


def test_board_keeps_games_won_and_total_games():
    assert canonical_tennis_stat_key("Games Won") == "games_won"
    assert canonical_tennis_stat_key("Total Games Won") == "games_won"
    assert canonical_tennis_stat_key("Total Games") == "total_games"
    assert canonical_tennis_stat_key("games_played") == "total_games"


def test_unused_player_stats_are_ignored():
    assert canonical_tennis_stat_key("Aces") is None
    assert canonical_tennis_stat_key("Double Faults") is None
    assert canonical_tennis_stat_key("Break Points Won") is None
    assert canonical_tennis_stat_key("Tie Breaks") is None
    assert canonical_tennis_stat_key("Sets Won") is None
    assert canonical_tennis_stat_key("Fantasy Score") is None
    assert canonical_tennis_stat_key("1st Set Games Won") is None


def test_game_markets_map_to_board_keys():
    assert canonical_tennis_game_market("moneyline") == "moneyline"
    assert canonical_tennis_game_market("spread") == "games_spread"
    assert canonical_tennis_game_market("total") == "total_games"
    assert canonical_tennis_game_market("set_spread") is None
    assert canonical_tennis_game_market("total_sets") is None
